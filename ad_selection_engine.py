# -*- coding: utf-8 -*-
"""
AutoTele Intelligent Ad Selection, Personalization, Credibility & Anti-Repetition Engine
========================================================================================
Centralized, reusable engine powering all AutoTele advertisement publishing paths.

Key responsibilities:
  1. Channel-aware template scoring & weighted selection (no external AI APIs).
  2. Strict separation between publishing channel and destination/promoted channel.
  3. Credibility & urgency validation (no fabricated seats, countdowns, or fake profits).
  4. Dynamic variable resolution with 100% backward compatibility & zero dangling placeholders.
  5. Strict programmatic word-count (8-15 words) and line-count (max 2-3 lines) enforcement.
  6. Persistent per-tenant, per-publishing-channel anti-repetition & similarity detection.
  7. Performance-weighted selection using verified clicks/joins (never raw views).
"""

from __future__ import annotations

import hashlib
import html as _html
import logging
import random
import re
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from ad_template_library import (
    AD_TEMPLATE_LIBRARY,
    TEMPLATE_BY_ID,
    AdTemplateSpec,
    count_ad_words,
    count_rendered_lines,
    extract_body_and_links,
    extract_opening_phrase,
    normalize_arabic_for_similarity,
    shorten_entity_name,
)
from channel_intelligence import PublishingChannelContext, get_publishing_channel_context

logger = logging.getLogger(__name__)

# In-memory fallback history & attribution dedup strictly keyed per tenant_id
_LOCAL_AD_HISTORY: Dict[Tuple[int, int], List[Dict[str, Any]]] = {}
_LOCAL_AD_HISTORY_MAX = 30
_LOCAL_JOIN_DEDUP: Dict[Tuple[int, int], Dict[int, float]] = {}
_LOCAL_REALTIME_JOIN_COUNTER: Dict[Tuple[int, int], int] = {}
AD_ATTRIBUTION_WINDOW_SECONDS = 21600  # 6 hours attribution window

# Known placeholder tokens to guarantee no unresolved placeholders ever leak
_KNOWN_PLACEHOLDERS_RE = re.compile(
    r"[\{\[]\s*(?:title|destination_name|channel_name|channel|channel_topic|"
    r"channel_category|offer|event|milestone|current_day|day|date|members|"
    r"target_members|link|extra_link|extra_target_link)\s*[\}\]]",
    re.IGNORECASE,
)

# Legacy fabricated/misleading patterns prohibited by Credibility Validation (Section 6)
_FABRICATED_CLAIM_PATTERNS = (
    re.compile(r"لأول\s+\d+\s+(?:شخص|مشترك|عضو)", re.IGNORECASE),
    re.compile(r"لـ\s*\d+\s+(?:شخصاً|شخص)\s*فقط", re.IGNORECASE),
    re.compile(r"لمدة\s+(?:دقيقتين|دقائق|دقيقة|\d+\s+دق)", re.IGNORECASE),
    re.compile(r"بعد\s+(?:ساعة|قليل|10\s+دقايق)", re.IGNORECASE),
    re.compile(r"(?:أرباح|ارباح)\s+(?:مضمونة|خيالية)", re.IGNORECASE),
    re.compile(r"بدون\s+(?:أي|اي)\s+مخاطرة", re.IGNORECASE),
    re.compile(r"نسبة\s+نجاح\s+\d+%", re.IGNORECASE),
    re.compile(r"زيرو\s+انعكاس", re.IGNORECASE),
    re.compile(r"اكتمال\s+المقاعد", re.IGNORECASE),
)

_ARABIC_DAYS = {
    0: "الإثنين",
    1: "الثلاثاء",
    2: "الأربعاء",
    3: "الخميس",
    4: "الجمعة",
    5: "السبت",
    6: "الأحد",
}


# ============================================================================
# Similarity & Anti-Repetition Helpers
# ============================================================================

def compute_text_similarity(text_a: str, text_b: str) -> float:
    """
    Compute blended unigram Jaccard + bigram overlap between two Arabic ad bodies.
    Returns float in [0.0, 1.0].
    """
    tokens_a = normalize_arabic_for_similarity(text_a)
    tokens_b = normalize_arabic_for_similarity(text_b)
    if not tokens_a or not tokens_b:
        return 0.0

    set_a = set(tokens_a)
    set_b = set(tokens_b)
    union = set_a | set_b
    jaccard = len(set_a & set_b) / len(union) if union else 0.0

    bigrams_a = set(zip(tokens_a, tokens_a[1:])) if len(tokens_a) >= 2 else set()
    bigrams_b = set(zip(tokens_b, tokens_b[1:])) if len(tokens_b) >= 2 else set()
    if bigrams_a and bigrams_b:
        bi_union = bigrams_a | bigrams_b
        bi_jaccard = len(bigrams_a & bigrams_b) / len(bi_union)
        return (0.65 * jaccard) + (0.35 * bi_jaccard)
    return jaccard


def has_fabricated_claims(text: str) -> bool:
    """Return True if text contains prohibited fabricated scarcity/profit claims."""
    if not text:
        return False
    return any(pat.search(text) for pat in _FABRICATED_CLAIM_PATTERNS)


# ============================================================================
# Credibility & Campaign Context Validation (Section 6)
# ============================================================================

def _is_offer_active_and_verified(campaign_context: Optional[Dict[str, Any]]) -> bool:
    if not campaign_context:
        return False
    offer = str(campaign_context.get("offer") or "").strip()
    if not offer:
        return False
    expires_at = campaign_context.get("offer_expires_at")
    if isinstance(expires_at, datetime):
        exp_utc = expires_at if expires_at.tzinfo else expires_at.replace(tzinfo=timezone.utc)
        if exp_utc <= datetime.now(timezone.utc):
            return False
    elif isinstance(expires_at, (int, float)) and expires_at <= time.time():
        return False
    return True


def _is_free_verified(campaign_context: Optional[Dict[str, Any]]) -> bool:
    if not campaign_context:
        return False
    if campaign_context.get("is_free") is True:
        return True
    offer = str(campaign_context.get("offer") or "").strip()
    if offer and ("مجان" in offer or "free" in offer.lower()):
        return True
    return False


def _is_event_verified(campaign_context: Optional[Dict[str, Any]]) -> bool:
    if not campaign_context:
        return False
    return bool(str(campaign_context.get("event") or "").strip())


def _is_milestone_verified(campaign_context: Optional[Dict[str, Any]]) -> bool:
    if not campaign_context:
        return False
    return bool(str(campaign_context.get("milestone") or "").strip())


def _is_new_content_verified(campaign_context: Optional[Dict[str, Any]]) -> bool:
    if not campaign_context:
        return False
    return bool(
        campaign_context.get("has_new_content") is True
        or str(campaign_context.get("new_content") or "").strip()
    )


def validate_template_credibility(
    spec: AdTemplateSpec,
    campaign_context: Optional[Dict[str, Any]] = None,
) -> bool:
    """
    Ensure every selected template satisfies real urgency & credibility rules:
      - Never invent limited seats, countdowns, unverified free claims, events, milestones, or new content.
    """
    if not spec.enabled:
        return False
    if has_fabricated_claims(spec.text):
        return False

    urgency = spec.urgency_type or "none"
    if urgency == "verified_offer":
        return _is_offer_active_and_verified(campaign_context)
    if urgency == "verified_free":
        return _is_free_verified(campaign_context)
    if urgency == "verified_event":
        return _is_event_verified(campaign_context)
    if urgency == "verified_milestone":
        return _is_milestone_verified(campaign_context)
    if urgency == "verified_new_content":
        return _is_new_content_verified(campaign_context)
    return True


def build_verified_variable_map(
    destination_name: str,
    channel_context: Optional[PublishingChannelContext] = None,
    campaign_context: Optional[Dict[str, Any]] = None,
    members_count: Optional[int] = None,
    prefer_short_names: bool = True,
) -> Dict[str, str]:
    """
    Build verified placeholder values with strict entity separation:
      - destination_name always reflects the promoted destination.
      - channel_name / channel_topic / channel_category reflect ONLY the publishing channel.
    """
    dest_clean = shorten_entity_name(destination_name, max_words=3, max_chars=26) if prefer_short_names else (destination_name or "").strip()
    if not dest_clean and destination_name:
        dest_clean = str(destination_name).strip()[:28]

    ctx = channel_context or PublishingChannelContext()
    pub_name = ctx.channel_name_short if prefer_short_names else ctx.channel_name
    if not pub_name and ctx.channel_name:
        pub_name = shorten_entity_name(ctx.channel_name, max_words=3, max_chars=24)

    now_utc = datetime.now(timezone.utc)
    day_str = _ARABIC_DAYS.get(now_utc.weekday(), "اليوم")
    date_str = now_utc.strftime("%Y-%m-%d")

    formatted_members = f"{members_count:,}" if (members_count and members_count > 0) else "1,000+"

    camp = campaign_context or {}
    offer_val = str(camp.get("offer") or "").strip()
    event_val = str(camp.get("event") or "").strip()
    milestone_val = str(camp.get("milestone") or "").strip()

    return {
        "destination_name": dest_clean,
        "channel_name": pub_name,
        "channel_topic": (ctx.channel_topic or "").strip(),
        "channel_category": (ctx.channel_category_ar or "").strip(),
        "offer": shorten_entity_name(offer_val, max_words=4, max_chars=32) if offer_val else "",
        "event": shorten_entity_name(event_val, max_words=4, max_chars=32) if event_val else "",
        "milestone": shorten_entity_name(milestone_val, max_words=4, max_chars=32) if milestone_val else "",
        "current_day": day_str,
        "day": day_str,
        "date": date_str,
        "members": formatted_members,
    }


def has_required_variables(
    spec: AdTemplateSpec,
    var_map: Dict[str, str],
) -> bool:
    """Return True only if every required variable has a non-empty verified value."""
    for req in spec.required_variables:
        if not str(var_map.get(req) or "").strip():
            return False
    return True


# ============================================================================
# Formatting, Placeholder Resolution & Strict Length Enforcement
# ============================================================================

def _replace_case_variants(text: str, key: str, value: str) -> str:
    """Replace {key}, {KEY}, [key], [KEY] cleanly."""
    variants = (
        f"{{{key.lower()}}}",
        f"{{{key.upper()}}}",
        f"[{key.lower()}]",
        f"[{key.upper()}]",
    )
    out = text
    for token in variants:
        if token in out:
            out = out.replace(token, value)
    return out


def enforce_ad_length_constraints(
    rendered_text: str,
    max_words: int = 15,
    max_lines: int = 3,
    prefer_max_body_lines: int = 1,
) -> str:
    """
    Programmatically enforce word-count (<= max_words) and line-count constraints
    while preserving link lines on the final separate line and avoiding broken HTML tags.
    """
    if not rendered_text:
        return rendered_text

    body, link_lines = extract_body_and_links(rendered_text)
    if not body:
        return rendered_text

    # Collapse multi-line body if it exceeds preferred line limit
    body_lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    if len(body_lines) > max(1, max_lines - (1 if link_lines else 0)):
        # Keep lines compact without exceeding line allowance
        allowed_body_lines = max(1, max_lines - (1 if link_lines else 0))
        if allowed_body_lines == 1:
            body = " ".join(body_lines)
        else:
            body = "\n".join(body_lines[:allowed_body_lines])

    # Trim excess words if body exceeds max_words
    if count_ad_words(body) > max_words:
        # Strip HTML tags safely before word-trimming so we never slice inside a tag
        plain_body = re.sub(r"<[^>]+>", "", body)
        raw_lines = [ln.strip() for ln in plain_body.splitlines() if ln.strip()]
        kept_lines: List[str] = []
        words_used = 0
        for ln in raw_lines:
            tokens = ln.split()
            line_kept: List[str] = []
            for tok in tokens:
                tok_words = count_ad_words(tok)
                if words_used + tok_words <= max_words:
                    line_kept.append(tok)
                    words_used += tok_words
                else:
                    break
            if line_kept:
                kept_lines.append(" ".join(line_kept))
            if words_used >= max_words:
                break
        body = "\n".join(kept_lines) if kept_lines else " ".join(plain_body.split()[:max_words])

    # Ensure line limit after link line
    final_body_lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    if len(final_body_lines) > prefer_max_body_lines and link_lines and (len(final_body_lines) + len(link_lines) > max_lines):
        final_body_lines = [" ".join(final_body_lines)]
        body = final_body_lines[0]

    if link_lines:
        return f"{body}\n" + "\n\n".join(link_lines)
    return body


def render_ad_template(
    template: str,
    title: str,
    link: str,
    extra_link: Optional[str] = None,
    members_count: Optional[int] = None,
    publishing_channel_name: Optional[str] = None,
    publishing_channel_topic: Optional[str] = None,
    publishing_channel_category: Optional[str] = None,
    offer: Optional[str] = None,
    event: Optional[str] = None,
    milestone: Optional[str] = None,
    is_user_template: bool = True,
    enforce_limits: bool = False,
    max_words: int = 15,
    max_lines: int = 3,
    name_max_words: int = 3,
) -> str:
    """
    Unified safe placeholder & markdown renderer for both new and legacy templates.
    Guarantees:
      - Zero unresolved placeholders remain.
      - Destination `{title}` / `{destination_name}` NEVER replaced with publishing channel name.
      - Legacy user templates using `[CHANNEL_NAME]` without `{title}`/`{destination_name}` preserve destination mapping.
      - Optional strict programmatic length & line enforcement (`enforce_limits=True`).
    """
    raw_dest = str(title or "").strip()
    if (enforce_limits or is_user_template is False) and raw_dest:
        dest_value = shorten_entity_name(raw_dest, max_words=name_max_words, max_chars=24) or raw_dest[:24]
    else:
        dest_value = raw_dest
    safe_dest = _html.escape(dest_value) if dest_value else ""

    raw_pub_name = str(publishing_channel_name or "").strip()
    if raw_pub_name:
        pub_short = shorten_entity_name(raw_pub_name, max_words=name_max_words, max_chars=22) if (enforce_limits or is_user_template is False) else raw_pub_name
    else:
        pub_short = ""
    safe_pub_name = _html.escape(pub_short) if pub_short else ""

    safe_link = _html.escape(link) if link else ""
    if safe_link and "t.me/c/" in safe_link:
        safe_link = ""

    extra_items: List[str] = []
    if extra_link:
        for raw_line in str(extra_link).strip().splitlines():
            line_str = raw_line.strip()
            if line_str and "t.me/c/" not in line_str:
                extra_items.append(_html.escape(line_str))

    safe_extra = "\n\n".join(extra_items) if extra_items else ""
    if safe_link and safe_extra:
        combined_link = f"{safe_link}\n\n{safe_extra}"
    elif safe_extra:
        combined_link = safe_extra
    else:
        combined_link = safe_link

    formatted_members = f"{members_count:,}" if (members_count and members_count > 0) else "1,000+"

    now_utc = datetime.now(timezone.utc)
    date_str = now_utc.strftime("%Y-%m-%d")
    day_str = _ARABIC_DAYS.get(now_utc.weekday(), "اليوم")

    res = str(template or "")
    lower_tmpl = res.lower()

    # 1. Destination name placeholders (NEVER replaced with publishing channel name!)
    for dkey in ("destination_name", "title"):
        res = _replace_case_variants(res, dkey, safe_dest)

    # 2. Publishing channel placeholders (with backward compatibility for legacy user templates)
    has_explicit_dest_placeholder = any(
        tok in lower_tmpl for tok in ("{title}", "[title]", "{destination_name}", "[destination_name]")
    )
    if safe_pub_name and (not is_user_template or has_explicit_dest_placeholder):
        channel_name_val = safe_pub_name
    elif is_user_template and not has_explicit_dest_placeholder:
        # Backward compatibility: legacy UI inserted [CHANNEL_NAME] meaning promoted destination
        channel_name_val = safe_dest or "القناة"
    else:
        channel_name_val = "القناة"

    res = _replace_case_variants(res, "channel_name", channel_name_val)
    res = _replace_case_variants(res, "channel", channel_name_val)

    # 3. Topic, category, offer, event, milestone (safe verified fallbacks)
    safe_topic = _html.escape((publishing_channel_topic or "").strip() or "السوق")
    safe_category = _html.escape((publishing_channel_category or "").strip() or "التداول")
    safe_offer = _html.escape((offer or "").strip() or "محتوى القناة")
    safe_event = _html.escape((event or "").strip() or "تحركات السوق")
    safe_milestone = _html.escape((milestone or "").strip() or "تطوير القناة")

    res = _replace_case_variants(res, "channel_topic", safe_topic)
    res = _replace_case_variants(res, "channel_category", safe_category)
    res = _replace_case_variants(res, "offer", safe_offer)
    res = _replace_case_variants(res, "event", safe_event)
    res = _replace_case_variants(res, "milestone", safe_milestone)

    # 4. Members, date, day placeholders
    for mkey in ("members", "target_members"):
        res = _replace_case_variants(res, mkey, formatted_members)
    res = _replace_case_variants(res, "date", date_str)
    res = _replace_case_variants(res, "day", day_str)
    res = _replace_case_variants(res, "current_day", day_str)

    # 5. Link placeholders
    if combined_link:
        res = _replace_case_variants(res, "link", combined_link)
    else:
        res = _replace_case_variants(res, "link", "")
        res = re.sub(r"(\n|^)[^\n]*?(انضم|ادخل|الرابط|للتفاصيل|رابط الانضمام|تابع|الدخول)[^\n]*?👇[^\n]*", "", res)

    if extra_link:
        res = res.replace("{extra_link}", safe_extra).replace("[extra_link]", safe_extra)
        res = res.replace("{extra_target_link}", safe_extra).replace("[extra_target_link]", safe_extra)

    # Sweep any accidental remaining known placeholders and duplicate "قناة قناة"
    res = _KNOWN_PLACEHOLDERS_RE.sub("", res)
    res = re.sub(r"\b(قناة|قناه)\s+(?:قناة|قناه)\b", r"\1", res)
    res = re.sub(r"[ \t]{2,}", " ", res)

    # 6. Safe markdown conversions (preserving legacy compatibility)
    res = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", res)
    res = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", res)
    if "\n>" in res or res.startswith(">"):
        lines = res.split("\n")
        new_lines = []
        quote_acc = []
        for line in lines:
            if line.startswith(">") or line.startswith("&gt;"):
                clean_q = (
                    line[5:] if line.startswith("&gt; ")
                    else (line[4:] if line.startswith("&gt;")
                    else (line[2:] if line.startswith("> ") else line[1:]))
                )
                quote_acc.append(clean_q)
            else:
                if quote_acc:
                    new_lines.append(f"<blockquote>{chr(10).join(quote_acc)}</blockquote>")
                    quote_acc = []
                new_lines.append(line)
        if quote_acc:
            new_lines.append(f"<blockquote>{chr(10).join(quote_acc)}</blockquote>")
        res = "\n".join(new_lines)

    has_link = ("{link}" in lower_tmpl or "[link]" in lower_tmpl)
    if not has_link and combined_link:
        sep = "\n" if enforce_limits else "\n\n"
        res = res.rstrip() + f"{sep}{combined_link}"

    if enforce_limits:
        res = enforce_ad_length_constraints(res, max_words=max_words, max_lines=max_lines)

    return res.strip()


# ============================================================================
# Anti-Repetition & Performance Tracking Persistence
# ============================================================================

async def load_recent_channel_history(
    session: Any,
    tenant_id: int,
    publishing_channel_id: Optional[int],
    limit: int = 20,
) -> List[Dict[str, Any]]:
    """
    Load recent ad publications for (tenant_id, publishing_channel_id)
    from Redis cache, falling back to DB / in-memory store.
    """
    if publishing_channel_id is None:
        return []

    try:
        from cache_manager import get_channel_ad_history_cache
        cached = await get_channel_ad_history_cache(tenant_id, publishing_channel_id, limit=limit)
        if cached:
            return cached
    except Exception:
        pass

    # Fallback to DB if session is a real AsyncSession (skip mocks cleanly)
    if session is not None:
        try:
            from sqlalchemy import select
            from sqlalchemy.ext.asyncio import AsyncSession
            if isinstance(session, AsyncSession):
                from db_manager import AdPublicationHistory
                stmt = (
                    select(AdPublicationHistory)
                    .where(
                        AdPublicationHistory.telegram_account_id == tenant_id,
                        AdPublicationHistory.publishing_channel_id == publishing_channel_id,
                    )
                    .order_by(AdPublicationHistory.published_at.desc())
                    .limit(limit)
                )
                exec_res = await session.execute(stmt)
                rows = exec_res.scalars().all()
                if rows:
                    return [
                        {
                            "template_id": r.template_id,
                            "marketing_angle": r.marketing_angle,
                            "category": r.category,
                            "opening_phrase": r.opening_phrase,
                            "rendered_body": r.rendered_body,
                            "published_at": r.published_at.timestamp() if getattr(r, "published_at", None) else time.time(),
                        }
                        for r in rows
                    ]
        except Exception:
            pass

    return list(_LOCAL_AD_HISTORY.get((tenant_id, publishing_channel_id), []))[:limit]


async def record_ad_publication(
    session: Any,
    tenant_id: int,
    publishing_channel_id: Optional[int],
    destination_channel_id: Optional[int],
    template_id: str,
    marketing_angle: str,
    category: str,
    channel_category: str,
    rendered_text: str,
    campaign_id: Optional[int] = None,
    event_id: Optional[str] = None,
) -> None:
    """Persist publication record for anti-repetition and usage telemetry (fail-open & idempotent)."""
    body, _ = extract_body_and_links(rendered_text)
    opening = extract_opening_phrase(body, num_words=3)
    body_hash = hashlib.sha256(body.encode("utf-8")).hexdigest()
    now_ts = time.time()
    pub_event_id = event_id or str(uuid.uuid4())

    if publishing_channel_id is not None:
        entry = {
            "event_id": pub_event_id,
            "template_id": template_id,
            "marketing_angle": marketing_angle,
            "category": category,
            "channel_category": channel_category,
            "opening_phrase": opening,
            "rendered_body": body,
            "rendered_body_hash": body_hash,
            "destination_channel_id": destination_channel_id,
            "campaign_id": campaign_id,
            "published_at": now_ts,
        }
        mem_key = (tenant_id, publishing_channel_id)
        mem_list = _LOCAL_AD_HISTORY.setdefault(mem_key, [])
        if not any(existing.get("event_id") == pub_event_id for existing in mem_list):
            mem_list.insert(0, entry)
            if len(mem_list) > _LOCAL_AD_HISTORY_MAX:
                del mem_list[_LOCAL_AD_HISTORY_MAX:]

        try:
            from cache_manager import append_channel_ad_history_cache
            await append_channel_ad_history_cache(tenant_id, publishing_channel_id, entry)
        except Exception:
            pass

    if session is not None and publishing_channel_id is not None:
        try:
            from sqlalchemy.ext.asyncio import AsyncSession
            if isinstance(session, AsyncSession):
                from db_manager import AdPublicationHistory, AdTemplatePerformance
                from sqlalchemy.dialects.postgresql import insert as pg_insert
                session.add(
                    AdPublicationHistory(
                        telegram_account_id=tenant_id,
                        publishing_channel_id=publishing_channel_id,
                        destination_channel_id=destination_channel_id,
                        campaign_id=campaign_id,
                        template_id=template_id,
                        marketing_angle=marketing_angle,
                        category=category,
                        channel_category=channel_category,
                        opening_phrase=opening[:255],
                        rendered_body_hash=body_hash,
                        rendered_body=body,
                    )
                )
                perf_stmt = (
                    pg_insert(AdTemplatePerformance)
                    .values(
                        telegram_account_id=tenant_id,
                        template_id=template_id,
                        marketing_angle=marketing_angle,
                        channel_category=channel_category or "general",
                        usage_count=1,
                        link_clicks=0,
                        actual_joins=0,
                        conversion_rate=0.0,
                        last_used_at=datetime.now(timezone.utc),
                    )
                    .on_conflict_do_update(
                        constraint="uq_ad_perf_tenant_tmpl_cat",
                        set_={
                            "usage_count": AdTemplatePerformance.usage_count + 1,
                            "last_used_at": datetime.now(timezone.utc),
                            "updated_at": datetime.now(timezone.utc),
                        },
                    )
                )
                await session.execute(perf_stmt)
                await session.commit()
        except Exception as db_err:
            logger.debug(f"Non-fatal DB telemetry write skipped: {db_err}")


async def record_template_conversion_event(
    session: Any,
    tenant_id: int,
    template_id: str,
    marketing_angle: str = "general",
    channel_category: str = "general",
    clicks_delta: int = 0,
    joins_delta: int = 0,
) -> None:
    """
    Record measurable clicks or actual joins (NEVER views) for performance weighting.
    Uses atomic UPSERT on PostgreSQL and cleanly supports mocked sessions in tests.
    """
    if clicks_delta <= 0 and joins_delta <= 0:
        return
    if session is None:
        return
    try:
        from sqlalchemy import select
        from sqlalchemy.ext.asyncio import AsyncSession
        from db_manager import AdTemplatePerformance

        cat = channel_category or "general"
        if isinstance(session, AsyncSession):
            from sqlalchemy.dialects.postgresql import insert as pg_insert
            now_dt = datetime.now(timezone.utc)
            stmt_upsert = (
                pg_insert(AdTemplatePerformance)
                .values(
                    telegram_account_id=tenant_id,
                    template_id=template_id,
                    marketing_angle=marketing_angle,
                    channel_category=cat,
                    usage_count=1,
                    link_clicks=max(0, clicks_delta),
                    actual_joins=max(0, joins_delta),
                    conversion_rate=0.0,
                    last_used_at=now_dt,
                    updated_at=now_dt,
                )
                .on_conflict_do_update(
                    constraint="uq_ad_perf_tenant_tmpl_cat",
                    set_={
                        "link_clicks": AdTemplatePerformance.link_clicks + max(0, clicks_delta),
                        "actual_joins": AdTemplatePerformance.actual_joins + max(0, joins_delta),
                        "updated_at": now_dt,
                    },
                )
            )
            await session.execute(stmt_upsert)
            row = (
                await session.execute(
                    select(AdTemplatePerformance).where(
                        AdTemplatePerformance.telegram_account_id == tenant_id,
                        AdTemplatePerformance.template_id == template_id,
                        AdTemplatePerformance.channel_category == cat,
                    )
                )
            ).scalar_one_or_none()
            if row:
                uses = max(1, row.usage_count or 1)
                eff_conv = (row.actual_joins if row.actual_joins > 0 else row.link_clicks * 0.35) / uses
                row.conversion_rate = round(float(eff_conv), 4)
            await session.commit()
            return

        stmt = select(AdTemplatePerformance).where(
            AdTemplatePerformance.telegram_account_id == tenant_id,
            AdTemplatePerformance.template_id == template_id,
            AdTemplatePerformance.channel_category == cat,
        )
        row = (await session.execute(stmt)).scalar_one_or_none()
        if row:
            row.link_clicks = max(0, (row.link_clicks or 0) + clicks_delta)
            row.actual_joins = max(0, (row.actual_joins or 0) + joins_delta)
            uses = max(1, row.usage_count or 1)
            effective_conv = (row.actual_joins if row.actual_joins > 0 else row.link_clicks * 0.35) / uses
            row.conversion_rate = round(float(effective_conv), 4)
            row.updated_at = datetime.now(timezone.utc)
        else:
            uses = 1
            eff_conv = (joins_delta if joins_delta > 0 else clicks_delta * 0.35) / uses
            session.add(
                AdTemplatePerformance(
                    telegram_account_id=tenant_id,
                    template_id=template_id,
                    marketing_angle=marketing_angle,
                    channel_category=cat,
                    usage_count=1,
                    link_clicks=max(0, clicks_delta),
                    actual_joins=max(0, joins_delta),
                    conversion_rate=round(float(eff_conv), 4),
                    last_used_at=datetime.now(timezone.utc),
                )
            )
        await session.commit()
    except Exception as e:
        logger.debug(f"Failed to record conversion metrics for template {template_id}: {e}")


async def _find_recent_destination_ad(
    session: Any,
    tenant_id: int,
    destination_chat_id: int,
    window_seconds: int = AD_ATTRIBUTION_WINDOW_SECONDS,
) -> Optional[Dict[str, str]]:
    """
    Find the most recent published ad promoting `destination_chat_id` for this `tenant_id`
    within `window_seconds`. Strict tenant isolation enforced.
    """
    cutoff_dt = datetime.now(timezone.utc) - timedelta(seconds=window_seconds)
    cutoff_ts = time.time() - window_seconds

    if session is not None:
        try:
            from sqlalchemy import select
            from sqlalchemy.ext.asyncio import AsyncSession
            if isinstance(session, AsyncSession):
                from db_manager import AdPublicationHistory
                stmt = (
                    select(AdPublicationHistory)
                    .where(
                        AdPublicationHistory.telegram_account_id == tenant_id,
                        AdPublicationHistory.destination_channel_id == destination_chat_id,
                        AdPublicationHistory.published_at >= cutoff_dt,
                    )
                    .order_by(AdPublicationHistory.published_at.desc())
                    .limit(1)
                )
                row = (await session.execute(stmt)).scalar_one_or_none()
                if row:
                    return {
                        "template_id": row.template_id,
                        "marketing_angle": row.marketing_angle,
                        "channel_category": row.channel_category or "general",
                    }
        except Exception:
            pass

    # Local fallback scoped strictly to `tenant_id`
    latest_entry: Optional[Dict[str, Any]] = None
    latest_ts = 0.0
    for (t_id, _pub_cid), entries in _LOCAL_AD_HISTORY.items():
        if t_id != tenant_id:
            continue
        for entry in entries:
            if entry.get("destination_channel_id") != destination_chat_id:
                continue
            pub_ts = float(entry.get("published_at") or 0.0)
            if pub_ts >= cutoff_ts and pub_ts > latest_ts:
                latest_ts = pub_ts
                latest_entry = entry
    if latest_entry:
        return {
            "template_id": str(latest_entry["template_id"]),
            "marketing_angle": str(latest_entry.get("marketing_angle") or "general"),
            "channel_category": str(latest_entry.get("channel_category") or "general"),
        }
    return None


async def attribute_destination_join_conversion(
    session: Any,
    tenant_id: int,
    destination_chat_id: int,
    joins_delta: int = 1,
    user_id: Optional[int] = None,
    source: str = "chat_member_updated",
) -> bool:
    """
    Attribute verified join events (from real-time `ChatMemberUpdated` or periodic
    Telegram invite-link delta refresh) to the most recent ad promoting `destination_chat_id`.
    Prevents duplicate counting across real-time + periodic sources and preserves tenant isolation.
    """
    if joins_delta <= 0 or not destination_chat_id:
        return False

    now_ts = time.time()
    dedup_key = (tenant_id, destination_chat_id)

    if source == "chat_member_updated" and user_id is not None:
        # Check local & Redis dedup strictly per (tenant_id, destination_chat_id)
        seen_users = _LOCAL_JOIN_DEDUP.setdefault(dedup_key, {})
        # Prune expired entries > 24h
        if len(seen_users) > 500:
            expired_uids = [uid for uid, ts in seen_users.items() if (now_ts - ts) > 86400]
            for uid in expired_uids:
                seen_users.pop(uid, None)
        if user_id in seen_users and (now_ts - seen_users[user_id]) < 86400:
            return False

        try:
            from cache_manager import _run_ad_cache_op, _SENTINEL_ERR, redis_client
            r_key = f"tenant:{tenant_id}:ad_join_dedup:{destination_chat_id}:{user_id}"
            res = await _run_ad_cache_op(redis_client.set(r_key, "1", ex=86400, nx=True))
            if res is not _SENTINEL_ERR and not res:
                seen_users[user_id] = now_ts
                return False
        except Exception:
            pass

        seen_users[user_id] = now_ts

    attributed = await _find_recent_destination_ad(
        session=session,
        tenant_id=tenant_id,
        destination_chat_id=destination_chat_id,
    )
    if not attributed:
        return False

    net_delta = joins_delta
    if source == "invite_link_delta":
        # Subtract joins already attributed in real time since last refresh
        rt_count = _LOCAL_REALTIME_JOIN_COUNTER.pop(dedup_key, 0)
        try:
            from cache_manager import _run_ad_cache_op, _SENTINEL_ERR, redis_client
            rt_key = f"tenant:{tenant_id}:ad_rt_joins:{destination_chat_id}"
            raw_rt = await _run_ad_cache_op(redis_client.getdel(rt_key))
            if raw_rt is not _SENTINEL_ERR and raw_rt is not None:
                rt_count = max(rt_count, int(raw_rt))
        except Exception:
            pass
        net_delta = max(0, joins_delta - rt_count)
        if net_delta <= 0:
            return False
    elif source == "chat_member_updated":
        _LOCAL_REALTIME_JOIN_COUNTER[dedup_key] = _LOCAL_REALTIME_JOIN_COUNTER.get(dedup_key, 0) + net_delta
        try:
            from cache_manager import _run_ad_cache_op, redis_client
            rt_key = f"tenant:{tenant_id}:ad_rt_joins:{destination_chat_id}"
            await _run_ad_cache_op(redis_client.incrby(rt_key, net_delta))
            await _run_ad_cache_op(redis_client.expire(rt_key, 86400))
        except Exception:
            pass

    await record_template_conversion_event(
        session=session,
        tenant_id=tenant_id,
        template_id=attributed["template_id"],
        marketing_angle=attributed["marketing_angle"],
        channel_category=attributed["channel_category"],
        joins_delta=net_delta,
    )
    return True


async def load_performance_weights(
    session: Any,
    tenant_id: int,
    channel_category: str = "general",
) -> Dict[str, Dict[str, float]]:
    """
    Load per-template and per-angle performance metrics.
    Never penalizes templates lacking reliable conversion data.
    """
    perf_map: Dict[str, Dict[str, float]] = {}
    if session is None:
        return perf_map
    try:
        from sqlalchemy import select
        from sqlalchemy.ext.asyncio import AsyncSession
        if not isinstance(session, AsyncSession):
            return perf_map
        from db_manager import AdTemplatePerformance

        stmt = select(AdTemplatePerformance).where(
            AdTemplatePerformance.telegram_account_id == tenant_id
        )
        rows = (await session.execute(stmt)).scalars().all()
        for r in rows:
            cat_bonus = 1.15 if r.channel_category == channel_category else 1.0
            perf_map[r.template_id] = {
                "usage_count": float(r.usage_count or 0),
                "link_clicks": float(r.link_clicks or 0),
                "actual_joins": float(r.actual_joins or 0),
                "conversion_rate": float(r.conversion_rate or 0.0) * cat_bonus,
            }
    except Exception:
        pass
    return perf_map


# ============================================================================
# Intelligent Scoring & Weighted Selection Engine
# ============================================================================

def score_template_candidate(
    spec: AdTemplateSpec,
    channel_ctx: PublishingChannelContext,
    recent_history: Sequence[Dict[str, Any]],
    perf_stats: Optional[Dict[str, Dict[str, float]]] = None,
    cooldown_count: int = 15,
    cooldown_seconds: int = 21600,
) -> Tuple[float, bool]:
    """
    Score a candidate template given channel context, recent channel history,
    and optional reliable performance data.
    Returns (weight, is_eligible_without_relaxation).
    """
    now_ts = time.time()
    recent_slice = list(recent_history[:cooldown_count])

    recent_ids = {h.get("template_id") for h in recent_slice}
    recent_angles = [h.get("marketing_angle") for h in recent_slice[:3]]
    recent_openings = {h.get("opening_phrase") for h in recent_slice[:8] if h.get("opening_phrase")}
    recent_recent_time_ids = {
        h.get("template_id")
        for h in recent_history
        if (now_ts - float(h.get("published_at") or 0)) < cooldown_seconds
    }

    # Hard anti-repetition exclusion before relaxation
    in_cooldown = (spec.id in recent_ids) or (spec.id in recent_recent_time_ids)
    spec_opening = extract_opening_phrase(spec.text, num_words=3)
    same_opening = bool(spec_opening and spec_opening in recent_openings)

    ctx_set = set(spec.context)
    primary_cat = channel_ctx.channel_category or "general"

    # Strict domain boundary: General (non-trading) channels NEVER receive trading-specific ads
    if primary_cat == "general" and not channel_ctx.is_trading_community:
        if "general" not in ctx_set:
            return 0.0, False

    # Niche mismatch filtering: do not send Gold-only copy to a Crypto-only channel,
    # or pure chart-discipline copy to a pure News channel, etc.
    niche_specific = {"gold", "forex", "crypto", "news"}
    spec_niches = ctx_set & niche_specific
    if spec_niches and "general" not in ctx_set and "general_trading" not in ctx_set:
        chan_niches = set(channel_ctx.subtopics) | {primary_cat}
        if primary_cat != "general" and not (spec_niches & chan_niches):
            return 0.0, False
    if primary_cat == "news" and "technical_analysis" in ctx_set and "news" not in ctx_set and not channel_ctx.is_technical_analysis:
        return 0.0, False

    # Context matching score (strong preference for exact channel-category templates)
    score = 1.0
    off_niche_multiplier = 1.0
    if primary_cat in ("gold", "forex"):
        is_pure_gf = bool(ctx_set & {"gold", "forex"}) and "news" not in ctx_set
        if is_pure_gf:
            score += 45.0
        elif ctx_set & {"gold", "forex"}:
            score += 18.0
        elif ctx_set & {"technical_analysis", "general_trading"}:
            score += 4.0
        else:
            off_niche_multiplier = 0.005
    elif primary_cat == "news":
        is_pure_news = "news" in ctx_set and spec.category == "economic_news_events"
        if is_pure_news:
            score += 45.0
        elif "news" in ctx_set:
            score += 20.0
        elif ctx_set & {"forex", "gold"}:
            score += 3.0
        else:
            off_niche_multiplier = 0.005
    elif primary_cat in ctx_set:
        score += 12.0
    elif any(sub in ctx_set for sub in channel_ctx.subtopics):
        score += 5.0
    elif "general" in ctx_set:
        score += 3.0

    # Audience level affinity
    if channel_ctx.audience_level == "beginners" and "beginners" in ctx_set:
        score += 1.8
    elif channel_ctx.audience_level == "experienced" and "beginners" in ctx_set and "educational" not in ctx_set:
        score *= 0.4

    # Tone affinity
    if spec.tone == channel_ctx.style_tone:
        score += 0.8

    # Variety bonuses/penalties across angles & length
    if spec.marketing_angle in recent_angles[:2]:
        score *= 0.35
    elif spec.marketing_angle in recent_angles:
        score *= 0.65

    if len(recent_slice) >= 1:
        last_cat = recent_slice[0].get("category")
        if spec.category == last_cat:
            score *= 0.4

    # Prefer ultra_short and short natural phrasing
    if spec.length in ("ultra_short", "short"):
        score += 0.4

    # Apply off-niche penalty AFTER additive tone/length bonuses
    score *= off_niche_multiplier

    # Performance weighting: ONLY boost when reliable conversion data exists;
    # NEVER penalize templates simply for lacking conversion metrics!
    if perf_stats and spec.id in perf_stats:
        st = perf_stats[spec.id]
        uses = st.get("usage_count", 0.0)
        joins = st.get("actual_joins", 0.0)
        clicks = st.get("link_clicks", 0.0)
        if uses >= 3 and (joins > 0 or clicks > 0):
            conv = st.get("conversion_rate", 0.0)
            boost = 1.0 + min(1.5, conv * 3.0)
            score *= boost

    eligible_strict = not in_cooldown and not same_opening
    if not eligible_strict:
        score *= 0.1
    return max(0.001, score), eligible_strict


class IntelligentAdSelector:
    """
    Stateful-optional engine coordinating context extraction, template selection,
    strict length/credibility validation, and anti-repetition tracking.
    """

    def __init__(self, library: Optional[Sequence[AdTemplateSpec]] = None):
        self.library: List[AdTemplateSpec] = list(library or AD_TEMPLATE_LIBRARY)

    async def select_and_format_builtin(
        self,
        session: Any,
        tenant_id: int,
        destination_name: str,
        target_link: str,
        extra_link: Optional[str] = None,
        members_count: Optional[int] = None,
        publishing_chat_id: Optional[int] = None,
        publishing_channel_title: Optional[str] = None,
        publishing_channel_description: Optional[str] = None,
        destination_chat_id: Optional[int] = None,
        campaign_context: Optional[Dict[str, Any]] = None,
        client: Any = None,
        template_index: Optional[int] = None,
        rng: Optional[random.Random] = None,
        channel_ctx: Optional[PublishingChannelContext] = None,
        perf_stats: Optional[Dict[str, Dict[str, float]]] = None,
    ) -> Tuple[str, AdTemplateSpec]:
        """
        Select the best built-in template for the publishing channel, render it safely,
        validate word/line limits and similarity, and record telemetry.
        """
        chooser = rng or random.Random()

        if channel_ctx is None:
            channel_ctx = await get_publishing_channel_context(
                tenant_id=tenant_id,
                publishing_chat_id=publishing_chat_id,
                publishing_channel_title=publishing_channel_title,
                publishing_channel_description=publishing_channel_description,
                client=client,
            )

        var_map = build_verified_variable_map(
            destination_name=destination_name,
            channel_context=channel_ctx,
            campaign_context=campaign_context,
            members_count=members_count,
            prefer_short_names=True,
        )

        recent_history = await load_recent_channel_history(
            session=session,
            tenant_id=tenant_id,
            publishing_channel_id=publishing_chat_id,
            limit=20,
        )

        if perf_stats is None:
            perf_stats = await load_performance_weights(
                session=session,
                tenant_id=tenant_id,
                channel_category=channel_ctx.channel_category,
            )

        # 1. Credibility & required-variables filtering
        valid_candidates = [
            spec for spec in self.library
            if validate_template_credibility(spec, campaign_context)
            and has_required_variables(spec, var_map)
        ]
        if not valid_candidates:
            valid_candidates = [
                spec for spec in self.library
                if spec.urgency_type == "none" and not spec.required_variables
            ]

        # 2. Score candidates
        strict_pool: List[Tuple[AdTemplateSpec, float]] = []
        relaxed_pool: List[Tuple[AdTemplateSpec, float]] = []
        for spec in valid_candidates:
            w, strict_ok = score_template_candidate(
                spec=spec,
                channel_ctx=channel_ctx,
                recent_history=recent_history,
                perf_stats=perf_stats,
            )
            if w <= 0:
                continue
            if strict_ok:
                strict_pool.append((spec, w))
            else:
                relaxed_pool.append((spec, w))

        ordered_attempts: List[AdTemplateSpec] = []
        working_strict = list(strict_pool)
        # Weighted sampling order without replacement from strict pool first
        if template_index is not None and len(working_strict) > 0 and not recent_history and publishing_chat_id is None:
            # Deterministic offset start when no channel history is active
            ordered_attempts.append(working_strict[template_index % len(working_strict)][0])

        while working_strict and len(ordered_attempts) < 25:
            specs_only = [s for s, _ in working_strict]
            weights_only = [w for _, w in working_strict]
            chosen = chooser.choices(specs_only, weights=weights_only, k=1)[0]
            ordered_attempts.append(chosen)
            working_strict = [(s, w) for s, w in working_strict if s.id != chosen.id]

        # Append relaxed candidates as fallback
        relaxed_sorted = sorted(relaxed_pool, key=lambda x: x[1], reverse=True)
        for s, _ in relaxed_sorted[:15]:
            if s not in ordered_attempts:
                ordered_attempts.append(s)

        recent_bodies = [h.get("rendered_body", "") for h in recent_history[:8] if h.get("rendered_body")]

        # 3. Render + strictly validate word count, line count & similarity
        for spec in ordered_attempts:
            for name_words in (3, 2):
                rendered = render_ad_template(
                    template=spec.text,
                    title=destination_name,
                    link=target_link,
                    extra_link=extra_link,
                    members_count=members_count,
                    publishing_channel_name=channel_ctx.channel_name,
                    publishing_channel_topic=channel_ctx.channel_topic,
                    publishing_channel_category=channel_ctx.channel_category_ar,
                    offer=var_map.get("offer"),
                    event=var_map.get("event"),
                    milestone=var_map.get("milestone"),
                    is_user_template=False,
                    enforce_limits=False,
                    name_max_words=name_words,
                )
                body_only, link_lines = extract_body_and_links(rendered)
                wc = count_ad_words(body_only)
                body_lc = count_rendered_lines(body_only)

                if wc < 8 or wc > 15:
                    continue
                if body_lc > 2:
                    continue
                if any(compute_text_similarity(body_only, prev) >= 0.55 for prev in recent_bodies):
                    continue

                await record_ad_publication(
                    session=session,
                    tenant_id=tenant_id,
                    publishing_channel_id=publishing_chat_id,
                    destination_channel_id=destination_chat_id,
                    template_id=spec.id,
                    marketing_angle=spec.marketing_angle,
                    category=spec.category,
                    channel_category=channel_ctx.channel_category,
                    rendered_text=rendered,
                    campaign_id=(campaign_context or {}).get("campaign_id"),
                )
                return rendered, spec

        # 4. Guaranteed safe domain-compliant fallback (if all attempts conflicted with similarity/length)
        safe_fallback = (
            ordered_attempts[0]
            if ordered_attempts
            else next(
                (
                    s for s in self.library
                    if s.urgency_type == "none"
                    and not s.required_variables
                    and ("general" in s.context if channel_ctx.channel_category == "general" else True)
                    and s.id not in {h.get("template_id") for h in recent_history[:3]}
                ),
                next((s for s in self.library if s.urgency_type == "none" and "general" in s.context), self.library[0]),
            )
        )
        rendered = render_ad_template(
            template=safe_fallback.text,
            title=destination_name,
            link=target_link,
            extra_link=extra_link,
            members_count=members_count,
            publishing_channel_name=channel_ctx.channel_name,
            publishing_channel_topic=channel_ctx.channel_topic,
            publishing_channel_category=channel_ctx.channel_category_ar,
            is_user_template=False,
            enforce_limits=True,
            max_words=15,
            max_lines=3,
        )
        await record_ad_publication(
            session=session,
            tenant_id=tenant_id,
            publishing_channel_id=publishing_chat_id,
            destination_channel_id=destination_chat_id,
            template_id=safe_fallback.id,
            marketing_angle=safe_fallback.marketing_angle,
            category=safe_fallback.category,
            channel_category=channel_ctx.channel_category,
            rendered_text=rendered,
            campaign_id=(campaign_context or {}).get("campaign_id"),
        )
        return rendered, safe_fallback

    async def select_and_format_from_user_pool(
        self,
        session: Any,
        tenant_id: int,
        user_templates: Sequence[str],
        destination_name: str,
        target_link: str,
        extra_link: Optional[str] = None,
        members_count: Optional[int] = None,
        publishing_chat_id: Optional[int] = None,
        publishing_channel_title: Optional[str] = None,
        destination_chat_id: Optional[int] = None,
        template_index: Optional[int] = None,
        enforce_limits: bool = True,
        client: Any = None,
    ) -> str:
        """
        Select and format from user-provided custom templates (channel-specific or tenant general)
        with backward-compatible rotation while honoring anti-repetition & strict length rules.
        """
        pool = [t for t in user_templates if isinstance(t, str) and t.strip()]
        if not pool:
            rendered, _ = await self.select_and_format_builtin(
                session=session,
                tenant_id=tenant_id,
                destination_name=destination_name,
                target_link=target_link,
                extra_link=extra_link,
                members_count=members_count,
                publishing_chat_id=publishing_chat_id,
                publishing_channel_title=publishing_channel_title,
                destination_chat_id=destination_chat_id,
                template_index=template_index,
                client=client,
            )
            return rendered

        channel_ctx = None
        if publishing_chat_id is not None or publishing_channel_title:
            try:
                channel_ctx = await get_publishing_channel_context(
                    tenant_id=tenant_id,
                    publishing_chat_id=publishing_chat_id,
                    publishing_channel_title=publishing_channel_title,
                    client=client,
                )
            except Exception:
                channel_ctx = None

        pub_name = channel_ctx.channel_name if channel_ctx else publishing_channel_title
        pub_topic = channel_ctx.channel_topic if channel_ctx else None
        pub_cat = channel_ctx.channel_category_ar if channel_ctx else None

        # Preserve deterministic round-robin when template_index is explicitly provided
        if template_index is not None:
            ordered_indices = [(template_index + offset) % len(pool) for offset in range(len(pool))]
        else:
            recent_history = await load_recent_channel_history(session, tenant_id, publishing_chat_id, limit=10)
            recent_bodies = {h.get("rendered_body", "") for h in recent_history}
            indices = list(range(len(pool)))
            random.shuffle(indices)
            # Prefer indices whose template doesn't match recent history
            fresh = []
            stale = []
            for idx in indices:
                probe = render_ad_template(
                    template=pool[idx],
                    title=destination_name,
                    link=target_link,
                    extra_link=extra_link,
                    members_count=members_count,
                    publishing_channel_name=pub_name,
                    publishing_channel_topic=pub_topic,
                    publishing_channel_category=pub_cat,
                    is_user_template=True,
                    enforce_limits=False,
                )
                probe_body, _ = extract_body_and_links(probe)
                if any(compute_text_similarity(probe_body, rb) >= 0.7 for rb in recent_bodies if rb):
                    stale.append(idx)
                else:
                    fresh.append(idx)
            ordered_indices = fresh + stale

        # Try candidates that naturally fit within 15 words / <= 3 lines first
        for idx in ordered_indices:
            raw_tmpl = pool[idx]
            rendered = render_ad_template(
                template=raw_tmpl,
                title=destination_name,
                link=target_link,
                extra_link=extra_link,
                members_count=members_count,
                publishing_channel_name=pub_name,
                publishing_channel_topic=pub_topic,
                publishing_channel_category=pub_cat,
                is_user_template=True,
                enforce_limits=False,
                name_max_words=3,
            )
            body_only, _ = extract_body_and_links(rendered)
            if not enforce_limits or (count_ad_words(body_only) <= 15 and count_rendered_lines(body_only) <= 2):
                tmpl_id = f"user_{hashlib.md5(raw_tmpl.encode('utf-8')).hexdigest()[:10]}"
                await record_ad_publication(
                    session=session,
                    tenant_id=tenant_id,
                    publishing_channel_id=publishing_chat_id,
                    destination_channel_id=destination_chat_id,
                    template_id=tmpl_id,
                    marketing_angle="user_custom",
                    category="user_custom",
                    channel_category=(channel_ctx.channel_category if channel_ctx else "general"),
                    rendered_text=rendered,
                )
                return rendered

        # Fallback: take primary candidate and programmatically enforce strict limits
        chosen_tmpl = pool[ordered_indices[0]]
        rendered = render_ad_template(
            template=chosen_tmpl,
            title=destination_name,
            link=target_link,
            extra_link=extra_link,
            members_count=members_count,
            publishing_channel_name=pub_name,
            publishing_channel_topic=pub_topic,
            publishing_channel_category=pub_cat,
            is_user_template=True,
            enforce_limits=enforce_limits,
            max_words=15,
            max_lines=3,
            name_max_words=2,
        )
        tmpl_id = f"user_{hashlib.md5(chosen_tmpl.encode('utf-8')).hexdigest()[:10]}"
        await record_ad_publication(
            session=session,
            tenant_id=tenant_id,
            publishing_channel_id=publishing_chat_id,
            destination_channel_id=destination_chat_id,
            template_id=tmpl_id,
            marketing_angle="user_custom",
            category="user_custom",
            channel_category=(channel_ctx.channel_category if channel_ctx else "general"),
            rendered_text=rendered,
        )
        return rendered


ad_selector = IntelligentAdSelector()
