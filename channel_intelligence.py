# -*- coding: utf-8 -*-
"""
Channel-Aware Contextual Intelligence Engine
============================================
Inspects ONLY the publishing/host channel (never the promoted destination!)
using cached channel metadata, public Telegram chat info, and a small
configurable sample of recent public messages.

Extracts privacy-safe high-level signals (topic, category, language, audience
level, tone) without copying raw message text or leaking private content.
Always fails open gracefully so publication never blocks if metadata/history
is inaccessible.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from ad_template_library import shorten_entity_name

logger = logging.getLogger(__name__)

DEFAULT_HISTORY_SAMPLE_LIMIT = int(os.getenv("AD_CHANNEL_HISTORY_SAMPLE_LIMIT", "10"))
DEFAULT_CONTEXT_CACHE_TTL = int(os.getenv("CHANNEL_CONTEXT_CACHE_TTL", "21600"))

# In-process fallback cache for environments/tests without Redis
_LOCAL_CTX_CACHE: Dict[Tuple[int, int], Tuple[float, dict]] = {}
_LOCAL_CTX_MAX_SIZE = 1000


@dataclass
class PublishingChannelContext:
    channel_id: Optional[int] = None
    channel_name: str = ""
    channel_name_short: str = ""
    channel_category: str = "general"
    channel_category_ar: str = "التداول والأسواق"
    channel_topic: str = "التداول"
    subtopics: List[str] = field(default_factory=list)
    language: str = "ar"
    audience_level: str = "mixed"  # beginners | experienced | mixed
    style_tone: str = "friendly"  # casual | analytical | professional | friendly
    is_gold: bool = False
    is_forex: bool = False
    is_crypto: bool = False
    is_educational: bool = False
    is_news_focused: bool = False
    is_technical_analysis: bool = False
    is_trading_community: bool = False
    has_description: bool = False
    history_messages_sampled: int = 0
    extracted_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PublishingChannelContext":
        valid_fields = {f.name for f in cls.__dataclass_fields__.values()}  # type: ignore[attr-defined]
        filtered = {k: v for k, v in (data or {}).items() if k in valid_fields}
        return cls(**filtered)


# Keyword signal dictionaries (lightweight local heuristic classification)
_GOLD_PATTERNS = (
    "ذهب", "الذهب", "xau", "xauusd", "gold", "أونصة", "اونصة", "سبائك", "المعدن الأصفر"
)
_FOREX_PATTERNS = (
    "فوركس", "forex", "عملات", "أزواج", "ازواج", "eurusd", "gbpusd", "usdjpy",
    "gbpjpy", "يورو", "باوند", "دولار", "ين", "نقطة", "بيب", "pip", "pips",
    "الداو", "داو جونز", "us30", "nas100", "ناسداك", "نفط", "usoil"
)
_CRYPTO_PATTERNS = (
    "كريبتو", "crypto", "بيتكوين", "بتكوين", "btc", "eth", "ايثيريوم",
    "عملات رقمية", "usdt", "بينانس", "binance", "altcoin", "سولانا", "sol"
)
_EDU_PATTERNS = (
    "تعلم", "تعليم", "شرح", "دورة", "كورس", "أساسيات", "اساسيات", "مبتدئ",
    "مبتدئين", "مفهوم", "درس", "كيف تتداول", "أكاديمية", "اكاديمية", "إدارة رأس المال",
    "ادارة راس المال", "نصائح", "توعية"
)
_NEWS_PATTERNS = (
    "أخبار", "اخبار", "خبر", "فدرالي", "الفيدرالي", "تضخم", "cpi", "nfp",
    "توظيف", "فائدة", "الفائدة", "باول", "بيانات", "اقتصاد", "اقتصادي", "مؤشر"
)
_TA_PATTERNS = (
    "تحليل فني", "تحليل", "شارت", "شموع", "شمعة", "سيولة", "عرض وطلب",
    "دعم", "مقاومة", "ترند", "كسر", "اختراق", "برايس أكشن", "برايس اكشن",
    "سمارت موني", "smc", "ict", "اوردر بلوك", "فجوة", "انعكاس", "تصحيح"
)
_BEGINNER_PATTERNS = (
    "مبتدئ", "مبتدئين", "من الصفر", "بداية", "للمبتدئين", "أول خطوة", "ببساطة", "سهل"
)
_EXPERIENCED_PATTERNS = (
    "مؤسسي", "smc", "ict", "اوردر بلوك", "prop firm", "شركات تمويل",
    "سكالبينج", "سوينج", "liquidity", "drawdown", "هيكلي", "اختلال توازن"
)
_CASUAL_EGYPTIAN_MARKERS = (
    "دلوقتي", "عشان", "النهارده", "كده", "ده", "دي", "شوف", "بص", "معانا", "ليكم", "عجبني", "كتير", "اوي"
)
_FORMAL_MSA_MARKERS = (
    "إليكم", "نقدم", "حيث", "تعتمد", "الأسواق", "التحليلية", "المتداولين", "بانتظام", "بوضوح", "متابعة"
)


def _count_pattern_hits(text_lower: str, patterns: Tuple[str, ...]) -> int:
    hits = 0
    for p in patterns:
        if p in text_lower:
            hits += text_lower.count(p)
    return hits


def detect_dominant_language(text: str) -> str:
    """Detect whether text is primarily Arabic, English, or mixed."""
    if not text:
        return "ar"
    ar_chars = len(re.findall(r"[\u0600-\u06FF]", text))
    en_chars = len(re.findall(r"[a-zA-Z]", text))
    total = ar_chars + en_chars
    if total == 0:
        return "ar"
    ar_ratio = ar_chars / total
    if ar_ratio >= 0.55:
        return "ar"
    if ar_ratio <= 0.20:
        return "en"
    return "mixed"


def analyze_channel_signals(
    channel_id: Optional[int],
    title: Optional[str],
    description: Optional[str] = None,
    recent_messages: Optional[List[str]] = None,
) -> PublishingChannelContext:
    """
    Pure local signal extraction from publishing channel title, description,
    and a small sample of recent messages. Returns privacy-safe metadata only.
    """
    clean_title = (title or "").strip()
    short_name = shorten_entity_name(clean_title, max_words=3, max_chars=24)

    # Weight title & description higher than individual history messages
    weighted_corpus_parts: List[str] = []
    if clean_title:
        weighted_corpus_parts.extend([clean_title] * 3)
    if description:
        weighted_corpus_parts.extend([description.strip()] * 2)

    msg_list = [m.strip() for m in (recent_messages or []) if isinstance(m, str) and m.strip()]
    weighted_corpus_parts.extend(msg_list)

    combined_text = " \n ".join(weighted_corpus_parts)
    combined_lower = combined_text.lower()

    raw_text_for_lang = " ".join(
        ([clean_title] if clean_title else [])
        + ([description] if description else [])
        + msg_list
    )
    language = detect_dominant_language(raw_text_for_lang)

    gold_score = _count_pattern_hits(combined_lower, _GOLD_PATTERNS)
    forex_score = _count_pattern_hits(combined_lower, _FOREX_PATTERNS)
    crypto_score = _count_pattern_hits(combined_lower, _CRYPTO_PATTERNS)
    edu_score = _count_pattern_hits(combined_lower, _EDU_PATTERNS)
    news_score = _count_pattern_hits(combined_lower, _NEWS_PATTERNS)
    ta_score = _count_pattern_hits(combined_lower, _TA_PATTERNS)

    is_gold = gold_score >= 2 or (clean_title and any(k in clean_title.lower() for k in ("ذهب", "xau", "gold")))
    is_forex = forex_score >= 2 or (clean_title and any(k in clean_title.lower() for k in ("فوركس", "forex", "عملات")))
    is_crypto = crypto_score >= 2 or (clean_title and any(k in clean_title.lower() for k in ("كريبتو", "crypto", "بيتكوين", "btc")))
    is_educational = edu_score >= 2 or (clean_title and any(k in clean_title.lower() for k in ("تعليم", "أكاديمية", "اكاديمية", "كورس", "شرح")))
    is_news_focused = news_score >= 2 or (clean_title and any(k in clean_title.lower() for k in ("أخبار", "اخبار", "اقتصاد")))
    is_technical_analysis = ta_score >= 2 or (clean_title and any(k in clean_title.lower() for k in ("تحليل", "شارت", "سيولة")))

    is_trading_community = bool(
        is_gold or is_forex or is_crypto or is_educational or is_news_focused or is_technical_analysis
        or any(k in combined_lower for k in ("تداول", "صفقات", "سوق", "السوق", "trading", "متداول", "استثمار"))
    )

    # Determine primary category and natural Arabic topic/category labels
    scores: List[Tuple[str, int, str, str]] = [
        ("gold", gold_score + (3 if is_gold else 0), "الذهب", "تداول الذهب"),
        ("forex", forex_score + (3 if is_forex else 0), "الفوركس", "أسواق العملات والفوركس"),
        ("crypto", crypto_score + (3 if is_crypto else 0), "العملات الرقمية", "سوق الكريبتو"),
        ("educational", edu_score + (2 if is_educational else 0), "التداول والتعليم", "المحتوى التعليمي"),
        ("news", news_score + (2 if is_news_focused else 0), "الأخبار الاقتصادية", "الأخبار والبيانات"),
        ("technical_analysis", ta_score + (2 if is_technical_analysis else 0), "التحليل الفني", "التحليل وقراءة الشارت"),
    ]
    scores.sort(key=lambda item: item[1], reverse=True)

    if scores[0][1] >= 2:
        primary_category, _, topic_ar, category_ar = scores[0]
    elif is_trading_community:
        primary_category = "general_trading"
        topic_ar = "التداول"
        category_ar = "مجتمع التداول"
    else:
        primary_category = "general"
        topic_ar = "المحتوى العام"
        category_ar = "المتابعة العامة"

    subtopics = [cat for cat, sc, _, _ in scores if sc >= 2]
    if is_trading_community and "general_trading" not in subtopics:
        subtopics.append("general_trading")

    # Audience level detection
    beg_hits = _count_pattern_hits(combined_lower, _BEGINNER_PATTERNS)
    exp_hits = _count_pattern_hits(combined_lower, _EXPERIENCED_PATTERNS)
    if beg_hits > exp_hits and beg_hits >= 1:
        audience_level = "beginners"
    elif exp_hits > beg_hits and exp_hits >= 2:
        audience_level = "experienced"
    else:
        audience_level = "mixed"

    # Style / tone detection
    casual_hits = _count_pattern_hits(combined_lower, _CASUAL_EGYPTIAN_MARKERS)
    formal_hits = _count_pattern_hits(combined_lower, _FORMAL_MSA_MARKERS)
    if is_technical_analysis and ta_score >= 3 and casual_hits <= 1:
        style_tone = "analytical"
    elif casual_hits > formal_hits:
        style_tone = "casual"
    elif formal_hits > casual_hits:
        style_tone = "professional"
    else:
        style_tone = "friendly"

    return PublishingChannelContext(
        channel_id=channel_id,
        channel_name=clean_title,
        channel_name_short=short_name,
        channel_category=primary_category,
        channel_category_ar=category_ar,
        channel_topic=topic_ar,
        subtopics=subtopics,
        language=language,
        audience_level=audience_level,
        style_tone=style_tone,
        is_gold=bool(is_gold),
        is_forex=bool(is_forex),
        is_crypto=bool(is_crypto),
        is_educational=bool(is_educational),
        is_news_focused=bool(is_news_focused),
        is_technical_analysis=bool(is_technical_analysis),
        is_trading_community=bool(is_trading_community),
        has_description=bool(description and description.strip()),
        history_messages_sampled=len(msg_list),
        extracted_at=time.time(),
    )


async def get_publishing_channel_context(
    tenant_id: int,
    publishing_chat_id: Optional[int] = None,
    publishing_channel_title: Optional[str] = None,
    publishing_channel_description: Optional[str] = None,
    client: Any = None,
    history_sample_limit: int = DEFAULT_HISTORY_SAMPLE_LIMIT,
    cache_ttl: int = DEFAULT_CONTEXT_CACHE_TTL,
) -> PublishingChannelContext:
    """
    Resolve and cache contextual intelligence for the publishing channel.
    Priority:
      1. Redis / local cache hit (if not expired).
      2. Cached channel entry from `get_channels_cache(tenant_id)`.
      3. Optional lightweight Telegram lookup (`get_chat` + small `get_chat_history` sample)
         when `client` is provided and accessible.
      4. Graceful fallback to title/description-only analysis.
    """
    if not publishing_chat_id and not publishing_channel_title:
        return PublishingChannelContext()

    now = time.time()

    # 1. Check Redis cache first, then local TTL fallback
    if publishing_chat_id is not None:
        try:
            from cache_manager import get_channel_context_cache
            cached_ctx = await get_channel_context_cache(tenant_id, publishing_chat_id)
            if cached_ctx:
                ctx = PublishingChannelContext.from_dict(cached_ctx)
                # Refresh short name if caller passed a fresher title
                if publishing_channel_title and not ctx.channel_name:
                    ctx.channel_name = publishing_channel_title.strip()
                    ctx.channel_name_short = shorten_entity_name(ctx.channel_name, max_words=3, max_chars=24)
                return ctx
        except Exception as e:
            logger.debug(f"Context Redis lookup skipped for tenant {tenant_id}, chat {publishing_chat_id}: {e}")

        local_entry = _LOCAL_CTX_CACHE.get((tenant_id, publishing_chat_id))
        if local_entry and (now - local_entry[0]) < cache_ttl:
            return PublishingChannelContext.from_dict(local_entry[1])

    title = (publishing_channel_title or "").strip()
    description = (publishing_channel_description or "").strip()
    recent_msgs: List[str] = []

    # 2. Check existing tenant channel cache for title/description if missing
    if publishing_chat_id is not None and not title:
        try:
            from cache_manager import get_channels_cache, is_redis_circuit_open
            if not is_redis_circuit_open():
                channels = await asyncio.wait_for(get_channels_cache(tenant_id), timeout=0.35)
                for ch in channels or []:
                    if ch.get("id") == publishing_chat_id:
                        title = (ch.get("title") or "").strip()
                        if not description:
                            description = (ch.get("description") or ch.get("about") or "").strip()
                        break
        except Exception:
            pass

    # 3. Inspect Telegram metadata & small recent message sample ONLY if client is active
    if client is not None and publishing_chat_id is not None:
        try:
            is_connected = getattr(client, "is_connected", True)
            if is_connected:
                if not description or not title:
                    try:
                        chat_obj = await client.get_chat(publishing_chat_id)
                        if chat_obj:
                            if not title:
                                title = (getattr(chat_obj, "title", None) or "").strip()
                            if not description:
                                description = (getattr(chat_obj, "description", None) or getattr(chat_obj, "bio", None) or "").strip()
                    except Exception as chat_err:
                        logger.debug(f"Channel get_chat skipped for {publishing_chat_id}: {chat_err}")

                if history_sample_limit > 0:
                    try:
                        async for msg in client.get_chat_history(publishing_chat_id, limit=history_sample_limit):
                            txt = getattr(msg, "text", None) or getattr(msg, "caption", None) or ""
                            if isinstance(txt, str) and txt.strip():
                                # Exclude links-only lines and keep compact excerpt for topic classification
                                recent_msgs.append(txt.strip()[:400])
                    except Exception as hist_err:
                        logger.debug(f"Channel history sampling skipped for {publishing_chat_id}: {hist_err}")
        except Exception as outer_err:
            logger.debug(f"Telegram client channel context inspection fallback for {publishing_chat_id}: {outer_err}")

    ctx = analyze_channel_signals(
        channel_id=publishing_chat_id,
        title=title,
        description=description,
        recent_messages=recent_msgs,
    )

    # Store in Redis & local fallback cache
    if publishing_chat_id is not None:
        ctx_dict = ctx.to_dict()
        if len(_LOCAL_CTX_CACHE) >= _LOCAL_CTX_MAX_SIZE:
            # Evict oldest 20%
            for k in list(_LOCAL_CTX_CACHE.keys())[: _LOCAL_CTX_MAX_SIZE // 5]:
                _LOCAL_CTX_CACHE.pop(k, None)
        _LOCAL_CTX_CACHE[(tenant_id, publishing_chat_id)] = (now, ctx_dict)
        try:
            from cache_manager import save_channel_context_cache
            await save_channel_context_cache(tenant_id, publishing_chat_id, ctx_dict, ttl=cache_ttl)
        except Exception:
            pass

    return ctx
