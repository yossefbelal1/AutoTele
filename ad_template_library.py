# -*- coding: utf-8 -*-
"""
AutoTele Advanced Human-Like Advertisement Template Library
==========================================================
Contains 185+ genuinely distinct, short (8-15 words), human-sounding Arabic
advertisement templates distributed across 19 marketing angles with:
  - Strict domain separation (General channels NEVER receive trading copy)
  - Strict credibility compliance (zero unsupported daily/new/trusted/community claims)
  - Full metadata & programmatic word/line counters
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


# ============================================================================
# Word & Line Counting + Safe Entity Shortening
# ============================================================================

_URL_RE = re.compile(r"https?://\S+|t\.me/\S+", re.IGNORECASE)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WORD_TOKEN_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FFa-zA-Z0-9]+")
_EMOJI_DECOR_RE = re.compile(
    r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F\u200D|•·►▶◀★☆✦✧❖◆◇■□●○【】\[\]()<>«»]+"
)


def strip_urls_and_tags(text: str) -> str:
    """Remove HTML tags and Telegram/HTTP URLs before counting ad copy words."""
    if not text:
        return ""
    cleaned = _HTML_TAG_RE.sub(" ", text)
    cleaned = _URL_RE.sub(" ", cleaned)
    cleaned = re.sub(r"[\{\[]\s*(?:extra_)?(?:target_)?link\s*[\}\]]", " ", cleaned, flags=re.IGNORECASE)
    return cleaned


def count_ad_words(text: str) -> int:
    """
    Count meaningful words (Arabic/Latin/numeric tokens) excluding URLs,
    HTML tags, punctuation, and standalone emojis.
    """
    body = strip_urls_and_tags(text)
    tokens = _WORD_TOKEN_RE.findall(body)
    return len(tokens)


def extract_body_and_links(text: str) -> Tuple[str, List[str]]:
    """Split a rendered message into its copy body and trailing link lines."""
    if not text:
        return "", []
    lines = [ln.rstrip() for ln in text.splitlines()]
    link_lines: List[str] = []
    body_lines: List[str] = []
    for ln in lines:
        stripped = ln.strip()
        if not stripped:
            continue
        if _URL_RE.fullmatch(stripped) or (
            ("http://" in stripped or "https://" in stripped or "t.me/" in stripped)
            and len(stripped.split()) == 1
        ):
            link_lines.append(stripped)
        else:
            body_lines.append(stripped)
    return "\n".join(body_lines), link_lines


def count_rendered_lines(text: str, max_chars_per_line: int = 58) -> int:
    """
    Estimate rendered line count in normal Telegram message view:
    non-empty lines plus soft-wrap lines if a single line is overly wide.
    """
    if not text:
        return 0
    total = 0
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            continue
        if _URL_RE.fullmatch(s):
            total += 1
        else:
            total += max(1, (len(s) + max_chars_per_line - 1) // max_chars_per_line)
    return total


def shorten_entity_name(name: Optional[str], max_words: int = 3, max_chars: int = 26) -> str:
    """
    Clean and shorten long channel/destination names naturally without cutting words.
    """
    if not name:
        return ""
    cleaned = _EMOJI_DECOR_RE.sub(" ", str(name))
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -–—_:;|/\\.,،!؟?")
    if not cleaned:
        return ""
    words = cleaned.split()
    kept: List[str] = []
    for w in words[:max_words]:
        candidate = " ".join(kept + [w])
        if len(candidate) <= max_chars or not kept:
            kept.append(w)
        else:
            break
    result = " ".join(kept).strip()
    if len(result) > max_chars and " " not in result:
        result = result[:max_chars]
    return result


def normalize_arabic_for_similarity(text: str) -> List[str]:
    """Normalize Arabic text into comparable word tokens for similarity checks."""
    body = strip_urls_and_tags(text).lower()
    body = re.sub(r"[\u064B-\u065F\u0670]", "", body)
    body = re.sub(r"[أإآ]", "ا", body)
    body = body.replace("ى", "ي").replace("ة", "ه")
    return _WORD_TOKEN_RE.findall(body)


def extract_opening_phrase(text: str, num_words: int = 3) -> str:
    """Extract normalized opening phrase (first N words) for anti-repetition."""
    tokens = normalize_arabic_for_similarity(text)
    return " ".join(tokens[:num_words])


# ============================================================================
# Template Metadata Schema
# ============================================================================

@dataclass(frozen=True)
class AdTemplateSpec:
    id: str
    text: str
    category: str
    marketing_angle: str
    tone: str
    length: str  # ultra_short | short | compact
    context: Tuple[str, ...]
    language: str = "ar"
    required_variables: Tuple[str, ...] = field(default_factory=tuple)
    urgency_type: str = "none"  # none | verified_free | verified_offer | verified_event | verified_milestone | verified_new_content | verified_daily_schedule
    enabled: bool = True


# ============================================================================
# 187 Genuinely Diverse Arabic Templates Across 19 Categories
# Rules enforced:
#   - Every template body is 8-13 raw words -> 8-15 words after substitution
#   - 1 body line + {link} on separate final line -> renders in 2 lines
#   - "general" context templates contain ZERO trading/gold/forex/chart terms
#   - Zero unsupported claims (daily updates, new content, trusted sources,
#     fabricated community preferences, fake scarcity, or profit promises)
#     unless explicitly gated via `urgency_type`
# ============================================================================

_RAW_TEMPLATE_SPECS: List[AdTemplateSpec] = [
    # ------------------------------------------------------------------
    # 1. Free Access and Generosity (verified_free) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="free_01",
        text="النهارده حابين نشارككم الوصول المجاني لمحتوى {destination_name} من هنا\n{link}",
        category="free_access_generosity",
        marketing_angle="free_sharing",
        tone="warm",
        length="short",
        context=("general", "gold", "forex", "crypto", "general_trading"),
        required_variables=("destination_name",),
        urgency_type="verified_free",
    ),
    AdTemplateSpec(
        id="free_02",
        text="متاح حالياً دخول مجاني لمتابعة محتوى {destination_name} عبر الرابط ده\n{link}",
        category="free_access_generosity",
        marketing_angle="free_access",
        tone="friendly",
        length="short",
        context=("general", "general_trading", "gold", "forex"),
        required_variables=("destination_name",),
        urgency_type="verified_free",
    ),
    AdTemplateSpec(
        id="free_03",
        text="تقدر تتابع محتوى القناة دي مجاناً وبدون أي شروط مسبقة\n{link}",
        category="free_access_generosity",
        marketing_angle="open_generosity",
        tone="casual",
        length="short",
        context=("general", "educational", "beginners"),
        urgency_type="verified_free",
    ),
    AdTemplateSpec(
        id="free_04",
        text="فتحنا الدخول المجاني للمحتوى اليوم عشان الكل يقدر يطلع عليه\n{link}",
        category="free_access_generosity",
        marketing_angle="free_access",
        tone="warm",
        length="short",
        context=("general", "general_trading", "educational"),
        urgency_type="verified_free",
    ),
    AdTemplateSpec(
        id="free_05",
        text="إتاحة مجانية لمتابعي {channel_name} للاطلاع على محتوى {destination_name} هنا\n{link}",
        category="free_access_generosity",
        marketing_angle="channel_free_share",
        tone="warm",
        length="short",
        context=("general", "gold", "forex", "general_trading"),
        required_variables=("channel_name", "destination_name"),
        urgency_type="verified_free",
    ),
    AdTemplateSpec(
        id="free_06",
        text="كل الشروحات والمواد في {destination_name} متاحة مجاناً للجميع حالياً\n{link}",
        category="free_access_generosity",
        marketing_angle="free_resources",
        tone="informative",
        length="short",
        context=("educational", "general", "general_trading"),
        required_variables=("destination_name",),
        urgency_type="verified_free",
    ),
    AdTemplateSpec(
        id="free_07",
        text="لو بتدور على متابعة مجانية ومرتبة للذهب والفوركس بص هنا\n{link}",
        category="free_access_generosity",
        marketing_angle="free_gold_forex",
        tone="casual",
        length="short",
        context=("gold", "forex", "general_trading"),
        urgency_type="verified_free",
    ),
    AdTemplateSpec(
        id="free_08",
        text="محتوى مجاني ومفتوح للجميع بدون أي اشتراك أو تعقيد هنا\n{link}",
        category="free_access_generosity",
        marketing_angle="no_barrier_access",
        tone="direct",
        length="short",
        context=("general", "beginners", "educational"),
        urgency_type="verified_free",
    ),
    AdTemplateSpec(
        id="free_09",
        text="الدخول متاح مجاناً لمتابعة التحديثات الاقتصادية والأخبار المهمة من هنا\n{link}",
        category="free_access_generosity",
        marketing_angle="free_news_access",
        tone="warm",
        length="short",
        context=("news", "forex", "gold"),
        urgency_type="verified_free",
    ),

    # ------------------------------------------------------------------
    # 2. Gifts and Unexpected Opportunities - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="gift_01",
        text="حاجة لطيفة حابين نشاركها مع المهتمين بتطوير معلوماتهم من هنا ❤️\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="audience_share",
        tone="warm",
        length="short",
        context=("general", "educational"),
    ),
    AdTemplateSpec(
        id="gift_02",
        text="إضافة لطيفة حابين نشاركها مع متابعي {channel_name} عبر الرابط ده\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="channel_share",
        tone="warm",
        length="short",
        context=("general", "general_trading", "gold", "forex", "news"),
        required_variables=("channel_name",),
    ),
    AdTemplateSpec(
        id="gift_03",
        text="قناة منظمة لمتابعة الشارت والتحليلات الهادية ممكن تهمك من هنا\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="trading_discovery",
        tone="casual",
        length="short",
        context=("technical_analysis", "gold", "forex", "general_trading"),
    ),
    AdTemplateSpec(
        id="gift_04",
        text="لقينا قناة مرتبة وحابين نسيب رابطها هنا للي مهتم يستكشفها\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="unexpected_find",
        tone="friendly",
        length="short",
        context=("general",),
    ),
    AdTemplateSpec(
        id="gift_05",
        text="فرصة كويسة تتعرف على محتوى {destination_name} وتقيمه بنفسك من هنا\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="opportunity_preview",
        tone="friendly",
        length="short",
        context=("general", "general_trading", "educational", "news"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="gift_06",
        text="فكرة ومحتوى مفيد في {destination_name} يستاهل تلقي عليه نظرة سريعة\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="unexpected_value",
        tone="curious",
        length="short",
        context=("general", "educational"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="gift_07",
        text="مشاركة مخصصة لمتابعي {channel_name} بتجمع ملخصات مفيدة عن الذهب والفوركس\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="gold_forex_gift",
        tone="warm",
        length="short",
        context=("gold", "forex"),
        required_variables=("channel_name",),
    ),
    AdTemplateSpec(
        id="gift_08",
        text="صادفنا {destination_name} النهارده وحسينا إنها قناة تستحق المتابعة والاستكشاف\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="serendipity",
        tone="casual",
        length="short",
        context=("general",),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="gift_09",
        text="لو تحب تضيف قناة جديدة لقائمتك على تليجرام شوف هنا\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="list_addition",
        tone="friendly",
        length="short",
        context=("general",),
    ),

    # ------------------------------------------------------------------
    # 3. Temporary Offers & Genuine Limited-Time Access (verified_offer) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="offer_01",
        text="متاح حالياً {offer} عبر {destination_name} تقدر تطلع عليه هنا\n{link}",
        category="temporary_offers",
        marketing_angle="verified_limited_offer",
        tone="informative",
        length="short",
        context=("offer", "general", "general_trading", "gold", "forex", "news"),
        required_variables=("offer", "destination_name"),
        urgency_type="verified_offer",
    ),
    AdTemplateSpec(
        id="offer_02",
        text="إتاحة مؤقتة الآن: {offer} متوفر للجميع عبر الرابط التالي\n{link}",
        category="temporary_offers",
        marketing_angle="verified_limited_offer",
        tone="direct",
        length="short",
        context=("offer", "general", "general_trading"),
        required_variables=("offer",),
        urgency_type="verified_offer",
    ),
    AdTemplateSpec(
        id="offer_03",
        text="لفترة العرض المعلنة فقط، تقدر تستفيد من {offer} من هنا\n{link}",
        category="temporary_offers",
        marketing_angle="verified_window",
        tone="professional",
        length="short",
        context=("offer", "general", "general_trading"),
        required_variables=("offer",),
        urgency_type="verified_offer",
    ),
    AdTemplateSpec(
        id="offer_04",
        text="لمتابعي {channel_name}، حالياً متاح {offer} تقدر تتابعه مباشرة هنا\n{link}",
        category="temporary_offers",
        marketing_angle="channel_verified_offer",
        tone="warm",
        length="short",
        context=("offer", "general", "general_trading"),
        required_variables=("offer", "channel_name"),
        urgency_type="verified_offer",
    ),
    AdTemplateSpec(
        id="offer_05",
        text="بخصوص الإتاحة المؤقتة الحالية، {offer} مفتوح للتجربة عبر الرابط ده\n{link}",
        category="temporary_offers",
        marketing_angle="verified_trial_access",
        tone="casual",
        length="short",
        context=("offer", "general"),
        required_variables=("offer",),
        urgency_type="verified_offer",
    ),
    AdTemplateSpec(
        id="offer_06",
        text="عرض مؤقت ومعلن في {destination_name}: {offer} متاح عبر الرابط\n{link}",
        category="temporary_offers",
        marketing_angle="verified_limited_offer",
        tone="direct",
        length="short",
        context=("offer", "general"),
        required_variables=("offer", "destination_name"),
        urgency_type="verified_offer",
    ),
    AdTemplateSpec(
        id="offer_07",
        text="لو بتستنى فرصة مناسبة، حالياً فيه {offer} تقدر تشوف تفاصيله\n{link}",
        category="temporary_offers",
        marketing_angle="verified_opportunity",
        tone="friendly",
        length="short",
        context=("offer", "general"),
        required_variables=("offer",),
        urgency_type="verified_offer",
    ),
    AdTemplateSpec(
        id="offer_08",
        text="تذكير لطيف بالإتاحة الحالية: {offer} ما زال متاحاً عبر القناة\n{link}",
        category="temporary_offers",
        marketing_angle="verified_reminder",
        tone="warm",
        length="short",
        context=("offer", "general"),
        required_variables=("offer",),
        urgency_type="verified_offer",
    ),
    AdTemplateSpec(
        id="offer_09",
        text="يمكن يناسبك العرض المتاح حالياً ({offer})، التفاصيل موجودة بالداخل\n{link}",
        category="temporary_offers",
        marketing_angle="verified_soft_offer",
        tone="casual",
        length="short",
        context=("offer", "general"),
        required_variables=("offer",),
        urgency_type="verified_offer",
    ),

    # ------------------------------------------------------------------
    # 4. Personal Recommendations - 9 templates (no fake endorsement claims)
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="prec_01",
        text="قناة لاحظت إنها منظمة وهادية في الطرح وحبيت أشاركها معاكم\n{link}",
        category="personal_recommendations",
        marketing_angle="calm_share",
        tone="warm",
        length="short",
        context=("general",),
    ),
    AdTemplateSpec(
        id="prec_02",
        text="حاجة حبيت أشاركها معاكم هنا، يمكن تفيد حد فيكم ❤️\n{link}",
        category="personal_recommendations",
        marketing_angle="thoughtful_share",
        tone="warm",
        length="short",
        context=("general", "general_trading"),
    ),
    AdTemplateSpec(
        id="prec_03",
        text="أسلوب الشرح في {destination_name} بسيط وواضح ويستاهل تاخد منه فكرة\n{link}",
        category="personal_recommendations",
        marketing_angle="style_note",
        tone="friendly",
        length="short",
        context=("general", "educational"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="prec_04",
        text="محتوى {destination_name} مرتب وبعيد عن المبالغة وتقدر تحكم عليه بنفسك\n{link}",
        category="personal_recommendations",
        marketing_angle="no_hype_share",
        tone="casual",
        length="short",
        context=("general", "general_trading"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="prec_05",
        text="لو بتفضل القنوات العملية اللي بتتكلم في المفيد بس شوف القناة\n{link}",
        category="personal_recommendations",
        marketing_angle="practical_filter",
        tone="casual",
        length="short",
        context=("general",),
    ),
    AdTemplateSpec(
        id="prec_06",
        text="قناة {destination_name} طريقتها واضحة ومنظمة لو تحب تلقي عليها نظرة\n{link}",
        category="personal_recommendations",
        marketing_angle="clear_format",
        tone="friendly",
        length="short",
        context=("general",),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="prec_07",
        text="محتوى مختصر ومباشر بيحترم وقت القارئ بدون حشو أو إطالة\n{link}",
        category="personal_recommendations",
        marketing_angle="respect_time",
        tone="direct",
        length="short",
        context=("general", "news"),
    ),
    AdTemplateSpec(
        id="prec_08",
        text="بما إننا مهتمين بمجال {channel_topic}، حبيت أشارككم القناة اللطيفة دي\n{link}",
        category="personal_recommendations",
        marketing_angle="topic_aligned_rec",
        tone="warm",
        length="short",
        context=("gold", "forex", "crypto", "news", "educational", "technical_analysis", "general_trading"),
        required_variables=("channel_topic",),
    ),
    AdTemplateSpec(
        id="prec_09",
        text="لو بتدور على قناة هادية ومفهومة في {channel_topic} بص هنا\n{link}",
        category="personal_recommendations",
        marketing_angle="topic_pointer",
        tone="casual",
        length="short",
        context=("gold", "forex", "crypto", "news", "educational", "technical_analysis"),
        required_variables=("channel_topic",),
    ),

    # ------------------------------------------------------------------
    # 5. Curiosity and Discovery - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="cur_01",
        text="فيه زاوية مختلفة لمتابعة حركة الأسواق ممكن تستكشفها من هنا\n{link}",
        category="curiosity_discovery",
        marketing_angle="fresh_market_perspective",
        tone="curious",
        length="short",
        context=("technical_analysis", "forex", "gold", "general_trading"),
    ),
    AdTemplateSpec(
        id="cur_02",
        text="فكرة لطيفة ومختصرة لفتت انتباهي وحبيت أشاركها معاكم من هنا\n{link}",
        category="curiosity_discovery",
        marketing_angle="interesting_find",
        tone="warm",
        length="short",
        context=("general",),
    ),
    AdTemplateSpec(
        id="cur_03",
        text="جرب تبص على محتوى القناة دي، الطرح فيها يستحق القراءة\n{link}",
        category="curiosity_discovery",
        marketing_angle="content_peek",
        tone="casual",
        length="short",
        context=("general",),
    ),
    AdTemplateSpec(
        id="cur_04",
        text="أحياناً فكرة واحدة مرتبة بتوضحلك موضوع كامل، تفضل من هنا\n{link}",
        category="curiosity_discovery",
        marketing_angle="clarity_insight",
        tone="informative",
        length="short",
        context=("general", "educational"),
    ),
    AdTemplateSpec(
        id="cur_05",
        text="ممكن تلاقي في {destination_name} إجابات لأفكار وأسئلة بتدور في بالك\n{link}",
        category="curiosity_discovery",
        marketing_angle="discovery_prompt",
        tone="curious",
        length="short",
        context=("general", "educational", "beginners"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="cur_06",
        text="نظرة سريعة على القناة دي ممكن تضيفلك زاوية جديدة ومفيدة\n{link}",
        category="curiosity_discovery",
        marketing_angle="new_angle",
        tone="friendly",
        length="short",
        context=("general",),
    ),
    AdTemplateSpec(
        id="cur_07",
        text="قنوات هادية ومرتبة زي {destination_name} دايماً تستاهل إنك تستكشفها بنفسك\n{link}",
        category="curiosity_discovery",
        marketing_angle="explore_quiet_channel",
        tone="curious",
        length="short",
        context=("general",),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="cur_08",
        text="شوف طريقة عرضهم لتفاصيل {channel_topic} من خلال الرابط التالي\n{link}",
        category="curiosity_discovery",
        marketing_angle="topic_approach",
        tone="curious",
        length="short",
        context=("gold", "forex", "crypto", "news", "technical_analysis", "general_trading"),
        required_variables=("channel_topic",),
    ),
    AdTemplateSpec(
        id="cur_09",
        text="تفصيلة صغيرة في قراءة الشارت مش الكل بياخد باله منها هنا\n{link}",
        category="curiosity_discovery",
        marketing_angle="chart_detail",
        tone="analytical",
        length="short",
        context=("technical_analysis", "gold", "forex"),
    ),

    # ------------------------------------------------------------------
    # 6. Educational Content & Useful Info - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="edu_01",
        text="للمهتمين بتعلم الفوركس وفهم الأسواق، فيه محتوى تعليمي مفيد هنا\n{link}",
        category="educational_content",
        marketing_angle="forex_education",
        tone="informative",
        length="short",
        context=("educational", "forex", "beginners", "general_trading"),
    ),
    AdTemplateSpec(
        id="edu_02",
        text="شروحات عملية ومبسطة لقراءة السوق وإدارة المخاطر بعيداً عن التعقيد\n{link}",
        category="educational_content",
        marketing_angle="risk_and_basics",
        tone="professional",
        length="short",
        context=("educational", "beginners", "technical_analysis", "general_trading"),
    ),
    AdTemplateSpec(
        id="edu_03",
        text="لو حابب تفهم سبب حركة السعر مش مجرد متابعتها، ادخل هنا\n{link}",
        category="educational_content",
        marketing_angle="price_logic",
        tone="analytical",
        length="short",
        context=("educational", "technical_analysis", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="edu_04",
        text="ملاحظات تعليمية مبسطة تساعدك تفهم أساسيات التداول بشكل أهدى وأوضح\n{link}",
        category="educational_content",
        marketing_angle="structured_learning",
        tone="informative",
        length="short",
        context=("educational", "general_trading", "beginners"),
    ),
    AdTemplateSpec(
        id="edu_05",
        text="محتوى تعليمي مركز في {destination_name} يشرح المفاهيم خطوة بخطوة\n{link}",
        category="educational_content",
        marketing_angle="step_by_step",
        tone="informative",
        length="short",
        context=("general", "educational", "beginners"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="edu_06",
        text="دروس قصيرة وأمثلة عملية على الشارت لكل مهتم بتعلم التحليل\n{link}",
        category="educational_content",
        marketing_angle="chart_examples",
        tone="friendly",
        length="short",
        context=("educational", "technical_analysis", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="edu_07",
        text="معلومات تطبيقية قصيرة عن التحليل وإدارة رأس المال تقدر تقرأها هنا\n{link}",
        category="educational_content",
        marketing_angle="bite_sized_trading_edu",
        tone="professional",
        length="short",
        context=("educational", "general_trading", "beginners"),
    ),
    AdTemplateSpec(
        id="edu_08",
        text="فهم أساسيات {channel_topic} بشكل سليم بيوفر عليك أخطاء كتير، شوف هنا\n{link}",
        category="educational_content",
        marketing_angle="avoid_mistakes",
        tone="informative",
        length="short",
        context=("educational", "gold", "forex", "crypto", "technical_analysis"),
        required_variables=("channel_topic",),
    ),
    AdTemplateSpec(
        id="edu_09",
        text="محتوى مخصص للي يحب يتعلم ويفهم الأمور بأسلوب هادي ومبسط\n{link}",
        category="educational_content",
        marketing_angle="general_learning",
        tone="friendly",
        length="short",
        context=("general", "educational", "beginners"),
    ),

    # ------------------------------------------------------------------
    # 7. Gold and Forex Market Updates - 16 templates (rich variety!)
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="gf_01",
        text="بما إننا كلنا متابعين الذهب هنا، حبيت أشارككم المصدر ده ❤️\n{link}",
        category="gold_forex_updates",
        marketing_angle="gold_community_fit",
        tone="warm",
        length="short",
        context=("gold", "forex"),
    ),
    AdTemplateSpec(
        id="gf_02",
        text="قراءة واضحة لحركة الفوركس والذهب ومستويات الأسعار متجمعة هنا\n{link}",
        category="gold_forex_updates",
        marketing_angle="gold_forex_overview",
        tone="informative",
        length="short",
        context=("gold", "forex"),
    ),
    AdTemplateSpec(
        id="gf_03",
        text="قراءة هادية لمستويات الذهب والأزواج الرئيسية بعيداً عن الضجيج\n{link}",
        category="gold_forex_updates",
        marketing_angle="calm_gold_analysis",
        tone="analytical",
        length="short",
        context=("gold", "forex", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="gf_04",
        text="لو بتتابع الذهب والعملات وعايز مصدر تاني مرتب بص هنا\n{link}",
        category="gold_forex_updates",
        marketing_angle="gold_forex_second_view",
        tone="friendly",
        length="short",
        context=("gold", "forex"),
    ),
    AdTemplateSpec(
        id="gf_05",
        text="متابعة منظمة على الذهب XAUUSD وأهم مناطق السيولة في {destination_name}\n{link}",
        category="gold_forex_updates",
        marketing_angle="gold_liquidity_zones",
        tone="analytical",
        length="short",
        context=("gold", "technical_analysis"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="gf_06",
        text="نظرة مرتبة على افتتاحات جلسات الفوركس وحركة العملات الرئيسية من هنا\n{link}",
        category="gold_forex_updates",
        marketing_angle="forex_sessions",
        tone="professional",
        length="short",
        context=("forex", "gold"),
    ),
    AdTemplateSpec(
        id="gf_07",
        text="رصد واضح لمناطق الاهتمام على الذهب والعملات بعيد عن العشوائية\n{link}",
        category="gold_forex_updates",
        marketing_angle="gold_key_zones",
        tone="analytical",
        length="short",
        context=("gold", "forex", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="gf_08",
        text="عشان متتشتتش في الشارت، قراءة الفوركس والذهب متجمعة بشكل مرتب هنا\n{link}",
        category="gold_forex_updates",
        marketing_angle="consolidated_gold_forex",
        tone="casual",
        length="short",
        context=("gold", "forex"),
    ),
    AdTemplateSpec(
        id="gf_09",
        text="لمتابعي {channel_name} المهتمين بالذهب، تقدروا تشوفوا {destination_name} من هنا\n{link}",
        category="gold_forex_updates",
        marketing_angle="channel_gold_rec",
        tone="warm",
        length="short",
        context=("gold", "forex"),
        required_variables=("channel_name", "destination_name"),
    ),
    AdTemplateSpec(
        id="gf_10",
        text="تحليلات شارت هادية على الذهب واليورو دولار تقدر تطلع عليها هنا\n{link}",
        category="gold_forex_updates",
        marketing_angle="gold_eurusd_charts",
        tone="analytical",
        length="short",
        context=("gold", "forex", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="gf_11",
        text="لو تركيزك على تداول الذهب والأزواج الرئيسية، القناة دي مناسبة ليك\n{link}",
        category="gold_forex_updates",
        marketing_angle="gold_forex_fit",
        tone="direct",
        length="short",
        context=("gold", "forex"),
    ),
    AdTemplateSpec(
        id="gf_12",
        text="أفكار تحليلية واضحة على XAUUSD والعملات تقدر تراجعها عبر الرابط ده\n{link}",
        category="gold_forex_updates",
        marketing_angle="xauusd_ideas",
        tone="professional",
        length="short",
        context=("gold", "forex"),
    ),
    AdTemplateSpec(
        id="gf_13",
        text="متابعة متزنة لتحركات الأونصة والدولار ومناطق الانعكاس المهمة من هنا\n{link}",
        category="gold_forex_updates",
        marketing_angle="ounce_usd_balance",
        tone="analytical",
        length="short",
        context=("gold", "forex"),
    ),
    AdTemplateSpec(
        id="gf_14",
        text="شوف قراءة {destination_name} لاتجاه الذهب والفوركس في الفترة الحالية\n{link}",
        category="gold_forex_updates",
        marketing_angle="dest_gold_outlook",
        tone="friendly",
        length="short",
        context=("gold", "forex"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="gf_15",
        text="نظرة فنية خفيفة على الفوركس والذهب بدون تعقيد أو مبالغة هنا\n{link}",
        category="gold_forex_updates",
        marketing_angle="light_gold_forex",
        tone="casual",
        length="short",
        context=("gold", "forex"),
    ),
    AdTemplateSpec(
        id="gf_16",
        text="للي بيتابعوا حركة الذهب والباوند والدولار، فيه طرح منظم هنا\n{link}",
        category="gold_forex_updates",
        marketing_angle="major_pairs_gold",
        tone="casual",
        length="short",
        context=("gold", "forex"),
    ),

    # ------------------------------------------------------------------
    # 8. Economic News & Upcoming Market Events - 16 templates (rich variety!)
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="news_01",
        text="متابعة مبسطة لأهم البيانات الاقتصادية وتأثيرها المباشر على حركة الأسواق\n{link}",
        category="economic_news_events",
        marketing_angle="macro_tracking",
        tone="informative",
        length="short",
        context=("news", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="news_02",
        text="لو بتحب تفهم أثر الأخبار الاقتصادية على العملات قبل ما تتحرك، شوف هنا\n{link}",
        category="economic_news_events",
        marketing_angle="news_impact_understanding",
        tone="friendly",
        length="short",
        context=("news", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="news_03",
        text="قراءة واضحة لأهم التقارير والبيانات الاقتصادية اللي بتحرك الأسواق هنا\n{link}",
        category="economic_news_events",
        marketing_angle="economic_reports_digest",
        tone="professional",
        length="short",
        context=("news", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="news_04",
        text="تفسير مبسط لرد فعل السوق مع الأخبار الاقتصادية المهمة من هنا\n{link}",
        category="economic_news_events",
        marketing_angle="news_reaction",
        tone="analytical",
        length="short",
        context=("news", "forex", "gold", "educational"),
    ),
    AdTemplateSpec(
        id="news_05",
        text="تغطية خاصة ومرتبة لأحداث {event} وتأثيرها المتوقع على السوق\n{link}",
        category="economic_news_events",
        marketing_angle="verified_event_coverage",
        tone="informative",
        length="short",
        context=("news", "forex", "gold"),
        required_variables=("event",),
        urgency_type="verified_event",
    ),
    AdTemplateSpec(
        id="news_06",
        text="استعد لمتابعة {event} بقراءة هادية لأهم المستويات في {destination_name}\n{link}",
        category="economic_news_events",
        marketing_angle="verified_event_prep",
        tone="professional",
        length="short",
        context=("news", "forex", "gold"),
        required_variables=("event", "destination_name"),
        urgency_type="verified_event",
    ),
    AdTemplateSpec(
        id="news_07",
        text="بدل ما تدور في مواقع أخبار كتير، ملخص الاقتصاد متجمع هنا\n{link}",
        category="economic_news_events",
        marketing_angle="news_digest",
        tone="casual",
        length="short",
        context=("news",),
    ),
    AdTemplateSpec(
        id="news_08",
        text="مواعيد البيانات الأمريكية وتأثير الدولار والذهب متابعة بشكل منظم هنا\n{link}",
        category="economic_news_events",
        marketing_angle="usd_gold_news",
        tone="informative",
        length="short",
        context=("news", "gold", "forex"),
    ),
    AdTemplateSpec(
        id="news_09",
        text="خليك متابع لأخبار السوق المهمة وتفسيراتها العملية من مصدر واحد\n{link}",
        category="economic_news_events",
        marketing_angle="single_source_news",
        tone="direct",
        length="short",
        context=("news",),
    ),
    AdTemplateSpec(
        id="news_10",
        text="أخبار البنوك المركزية وقرارات الفائدة والتضخم مشروحة بأسلوب واضح هنا\n{link}",
        category="economic_news_events",
        marketing_angle="central_banks_macro",
        tone="informative",
        length="short",
        context=("news", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="news_11",
        text="بما إننا بنتابع {channel_topic} في {channel_name}، القناة دي هتضيفلك كتير\n{link}",
        category="economic_news_events",
        marketing_angle="channel_news_affinity",
        tone="warm",
        length="short",
        context=("news",),
        required_variables=("channel_topic", "channel_name"),
    ),
    AdTemplateSpec(
        id="news_12",
        text="مهتم بمتابعة الأجندة الاقتصادية وتأثيرها على الدولار والسلع؟ تفضل هنا\n{link}",
        category="economic_news_events",
        marketing_angle="economic_calendar_question",
        tone="curious",
        length="short",
        context=("news", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="news_13",
        text="قراءة اقتصادية هادية بتفصل بين الخبر وتأثيره الفعلي على السعر هنا\n{link}",
        category="economic_news_events",
        marketing_angle="news_vs_price",
        tone="analytical",
        length="short",
        context=("news", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="news_14",
        text="كل ما يهم متابعي الأخبار الاقتصادية وتقارير التضخم والتوظيف في {destination_name}\n{link}",
        category="economic_news_events",
        marketing_angle="macro_inflation_nfp",
        tone="professional",
        length="short",
        context=("news",),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="news_15",
        text="ملخصات اقتصادية مختصرة توضحلك الصورة الكلية لحركة الأسواق العالمية هنا\n{link}",
        category="economic_news_events",
        marketing_angle="macro_big_picture",
        tone="professional",
        length="short",
        context=("news",),
    ),
    AdTemplateSpec(
        id="news_16",
        text="لو بتحب تقرأ تحليل الأخبار الاقتصادية بدون تهويل، شوف {destination_name}\n{link}",
        category="economic_news_events",
        marketing_angle="calm_news_analysis",
        tone="friendly",
        length="short",
        context=("news",),
        required_variables=("destination_name",),
    ),

    # ------------------------------------------------------------------
    # 9. Community and Belonging - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="comm_01",
        text="مساحة منظمة للمهتمين بالتداول وتبادل الأفكار والتحليلات بهدوء واحترام هنا\n{link}",
        category="community_belonging",
        marketing_angle="trading_space",
        tone="warm",
        length="short",
        context=("community", "general_trading", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="comm_02",
        text="لو بتحب تشارك اهتماماتك مع متابعين عندهم نفس الشغف، بص هنا\n{link}",
        category="community_belonging",
        marketing_angle="shared_interest",
        tone="friendly",
        length="short",
        context=("general", "community"),
    ),
    AdTemplateSpec(
        id="comm_03",
        text="مكان بيجتمع فيه متابعو الأسواق لمناقشة التحليلات وتبادل الخبرة بهدوء\n{link}",
        category="community_belonging",
        marketing_angle="discussion_hub",
        tone="warm",
        length="short",
        context=("community", "general_trading", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="comm_04",
        text="أجواء متابعة متزنة للمهتمين بالوعي والانضباط في الأسواق تقدر تشوفها هنا\n{link}",
        category="community_belonging",
        marketing_angle="disciplined_circle",
        tone="warm",
        length="short",
        context=("community", "general_trading", "beginners"),
    ),
    AdTemplateSpec(
        id="comm_05",
        text="لو بتحب تتابع وسط ناس عندهم نفس اهتماماتك، تقدر تنورنا هنا\n{link}",
        category="community_belonging",
        marketing_angle="belonging_invite",
        tone="casual",
        length="short",
        context=("general", "community"),
    ),
    AdTemplateSpec(
        id="comm_06",
        text="بين متابعي {channel_name} وقناة {destination_name} دايماً فيه مساحة مشتركة مفيدة\n{link}",
        category="community_belonging",
        marketing_angle="community_bridge",
        tone="warm",
        length="short",
        context=("general", "community", "general_trading", "gold", "forex", "news"),
        required_variables=("channel_name", "destination_name"),
    ),
    AdTemplateSpec(
        id="comm_07",
        text="انضم لمساحة نقاش منظمة في {destination_name} تركز على القيمة والفائدة\n{link}",
        category="community_belonging",
        marketing_angle="focused_discussion",
        tone="professional",
        length="short",
        context=("general", "community"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="comm_08",
        text="مجموعة متابعة لطيفة لكل مهتم بتبادل الرأي والمعرفة المفيدة هنا\n{link}",
        category="community_belonging",
        marketing_angle="friendly_circle",
        tone="friendly",
        length="short",
        context=("general", "community"),
    ),
    AdTemplateSpec(
        id="comm_09",
        text="المتابعة وسط ناس فاهمة في {channel_topic} بتسهل عليك الفهم كتير\n{link}",
        category="community_belonging",
        marketing_angle="supportive_network",
        tone="warm",
        length="short",
        context=("gold", "forex", "crypto", "news", "technical_analysis"),
        required_variables=("channel_topic",),
    ),

    # ------------------------------------------------------------------
    # 10. Sharing Knowledge for Free - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="know_01",
        text="هدف القناة بسيط: مشاركة المعرفة وتبسيط الأفكار المفيدة لكل مهتم هنا\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="knowledge_mission",
        tone="informative",
        length="short",
        context=("general", "educational"),
    ),
    AdTemplateSpec(
        id="know_02",
        text="محتوى معرفي مفتوح للجميع لنشر الوعي الصحيح في قراءة الأسواق\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="open_knowledge",
        tone="professional",
        length="short",
        context=("educational", "general_trading", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="know_03",
        text="أفكار وخلاصات عملية متاحة هنا عشان الكل يتعلم ويستفيد ببساطة\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="experience_sharing",
        tone="warm",
        length="short",
        context=("general", "educational"),
    ),
    AdTemplateSpec(
        id="know_04",
        text="كل معلومة مفيدة بتتشارك صح بتختصر عليك وقت ومجهود كبير هنا\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="knowledge_shortcut",
        tone="warm",
        length="short",
        context=("general", "educational", "beginners"),
    ),
    AdTemplateSpec(
        id="know_05",
        text="مشاركة خبرات وتجارب عملية في {destination_name} بأسلوب واضح ومباشر\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="practical_knowledge",
        tone="friendly",
        length="short",
        context=("general", "educational", "general_trading"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="know_06",
        text="منشورات توعوية عن إدارة المخاطر وفهم حركة الشارت تقدر تقرأها هنا\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="risk_awareness",
        tone="informative",
        length="short",
        context=("educational", "technical_analysis", "beginners", "general_trading"),
    ),
    AdTemplateSpec(
        id="know_07",
        text="لو بتؤمن إن التعلم في التداول هو الأساس، القناة دي ليك\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="education_first",
        tone="direct",
        length="short",
        context=("educational", "general_trading"),
    ),
    AdTemplateSpec(
        id="know_08",
        text="بوستات سريعة ومرتبة بتوضح المفاهيم بأسلوب سلس ومباشر في {destination_name}\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="accessible_posts",
        tone="casual",
        length="short",
        context=("general", "educational", "beginners"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="know_09",
        text="مكتبة منشورات مفيدة في مجال {channel_topic} متاحة للقراءة في أي وقت\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="open_archive",
        tone="informative",
        length="short",
        context=("gold", "forex", "crypto", "news", "technical_analysis", "educational"),
        required_variables=("channel_topic",),
    ),

    # ------------------------------------------------------------------
    # 11. New Content Announcements (verified_new_content) - 9 templates
    # Strictly gated: only used when verified new content flag/data exists
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="new_01",
        text="محتوى جديد متاح الآن في {destination_name} تقدر تتابعه من هنا\n{link}",
        category="new_content_announcements",
        marketing_angle="verified_fresh_content",
        tone="informative",
        length="short",
        context=("general", "general_trading", "news", "technical_analysis"),
        required_variables=("destination_name",),
        urgency_type="verified_new_content",
    ),
    AdTemplateSpec(
        id="new_02",
        text="سلسلة شروحات وملاحظات جديدة متاحة للعرض في {destination_name} هنا\n{link}",
        category="new_content_announcements",
        marketing_angle="verified_new_series",
        tone="friendly",
        length="short",
        context=("educational", "technical_analysis", "forex", "gold"),
        required_variables=("destination_name",),
        urgency_type="verified_new_content",
    ),
    AdTemplateSpec(
        id="new_03",
        text="إضافات جديدة ومرتبة متوفرة الآن لمتابعي {destination_name} عبر الرابط\n{link}",
        category="new_content_announcements",
        marketing_angle="verified_additions",
        tone="warm",
        length="short",
        context=("general", "general_trading"),
        required_variables=("destination_name",),
        urgency_type="verified_new_content",
    ),
    AdTemplateSpec(
        id="new_04",
        text="أقسام وموضوعات جديدة أضيفت مؤخراً في {destination_name}، تفضل بالاطلاع\n{link}",
        category="new_content_announcements",
        marketing_angle="verified_content_expansion",
        tone="informative",
        length="short",
        context=("general", "educational"),
        required_variables=("destination_name",),
        urgency_type="verified_new_content",
    ),
    AdTemplateSpec(
        id="new_05",
        text="ملخصات محدثة ومرتبة أصبحت جاهزة للقراءة الآن في {destination_name}\n{link}",
        category="new_content_announcements",
        marketing_angle="verified_updated_digest",
        tone="casual",
        length="short",
        context=("news", "gold", "forex", "general"),
        required_variables=("destination_name",),
        urgency_type="verified_new_content",
    ),
    AdTemplateSpec(
        id="new_06",
        text="خرائط مستويات وشروحات محدثة أصبحت متاحة في {destination_name} هنا\n{link}",
        category="new_content_announcements",
        marketing_angle="verified_updated_charts",
        tone="analytical",
        length="short",
        context=("technical_analysis", "gold", "forex"),
        required_variables=("destination_name",),
        urgency_type="verified_new_content",
    ),
    AdTemplateSpec(
        id="new_07",
        text="صيغة عرض جديدة ومختصرة لمحتوى {destination_name} متاحة الآن هنا\n{link}",
        category="new_content_announcements",
        marketing_angle="verified_format_update",
        tone="professional",
        length="short",
        context=("general", "general_trading"),
        required_variables=("destination_name",),
        urgency_type="verified_new_content",
    ),
    AdTemplateSpec(
        id="new_08",
        text="منشورات جديدة نزلت الآن في {destination_name} تقدر تشوفها مباشرة\n{link}",
        category="new_content_announcements",
        marketing_angle="verified_recent_posts",
        tone="informative",
        length="short",
        context=("general", "educational"),
        required_variables=("destination_name",),
        urgency_type="verified_new_content",
    ),
    AdTemplateSpec(
        id="new_09",
        text="إصدار جديد من المحتوى متوفر الآن عبر رابط {destination_name}\n{link}",
        category="new_content_announcements",
        marketing_angle="verified_release",
        tone="friendly",
        length="short",
        context=("general", "community"),
        required_variables=("destination_name",),
        urgency_type="verified_new_content",
    ),

    # ------------------------------------------------------------------
    # 12. Weekly and Daily Market Preparation - 9 templates (truthful, no fake daily promises)
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="prep_01",
        text="أفكار لمتابعة هادية في يوم {current_day} وأهم مستويات السوق هنا\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="day_prep",
        tone="analytical",
        length="short",
        context=("gold", "forex", "technical_analysis", "general_trading"),
        required_variables=("current_day",),
    ),
    AdTemplateSpec(
        id="prep_02",
        text="قبل ما تبدأ متابعة جلسات {current_day}، خد نظرة سريعة على القناة\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="pre_session_check",
        tone="friendly",
        length="short",
        context=("forex", "gold", "general_trading"),
        required_variables=("current_day",),
    ),
    AdTemplateSpec(
        id="prep_03",
        text="ترتيب أهم مناطق الاهتمام على الشارت في {destination_name} بدون تشتت\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="chart_levels",
        tone="professional",
        length="short",
        context=("technical_analysis", "gold", "forex"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="prep_04",
        text="نظرة واضحة تساعدك ترتب أولوياتك ومتابعتك للشارت قبل الحركة المهمة\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="chart_roadmap",
        tone="analytical",
        length="short",
        context=("technical_analysis", "forex", "gold", "general_trading"),
    ),
    AdTemplateSpec(
        id="prep_05",
        text="ملخصات اقتصادية مختصرة قبل الافتتاحات المهمة وتأثيرها على العملات هنا\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="pre_open_macro",
        tone="informative",
        length="short",
        context=("forex", "gold", "news"),
    ),
    AdTemplateSpec(
        id="prep_06",
        text="ملاحظات يوم {current_day} في {destination_name} مرتبة وواضحة لمتابعي الأسواق\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="day_outlook",
        tone="informative",
        length="short",
        context=("gold", "forex", "general_trading", "news"),
        required_variables=("current_day", "destination_name"),
    ),
    AdTemplateSpec(
        id="prep_07",
        text="ترتيب الشارت بدري بيوفر عليك قرارات متسرعة كتير، شوف هنا\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="chart_discipline",
        tone="educational",
        length="short",
        context=("technical_analysis", "educational", "general_trading"),
    ),
    AdTemplateSpec(
        id="prep_08",
        text="قائمة بأهم مستويات الذهب والعملات اللي تستحق المراقبة من هنا\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="watchlist",
        tone="analytical",
        length="short",
        context=("gold", "forex", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="prep_09",
        text="ابدأ يوم {current_day} بقراءة منظمة لمتابعة أخبار السوق هنا\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="day_news_routine",
        tone="warm",
        length="short",
        context=("news", "forex", "gold"),
        required_variables=("current_day",),
    ),

    # ------------------------------------------------------------------
    # 13. Invitations to Explore a Channel - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="exp_01",
        text="اكتشف قناة جديدة ممكن تضيف لمتابعتك وتستفيد من محتواها هنا\n{link}",
        category="channel_exploration_invites",
        marketing_angle="explore_invite",
        tone="friendly",
        length="ultra_short",
        context=("general",),
    ),
    AdTemplateSpec(
        id="exp_02",
        text="خد جولة سريعة في {destination_name} وشوف المحتوى بنفسك لو يناسبك\n{link}",
        category="channel_exploration_invites",
        marketing_angle="no_pressure_tour",
        tone="casual",
        length="short",
        context=("general", "general_trading", "gold", "forex", "news"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="exp_03",
        text="لو بتحب تجدد مصادر متابعتك على تليجرام، القناة دي تستحق نظرة\n{link}",
        category="channel_exploration_invites",
        marketing_angle="refresh_sources",
        tone="friendly",
        length="short",
        context=("general",),
    ),
    AdTemplateSpec(
        id="exp_04",
        text="تصفح المنشورات في {destination_name} واحكم بنفسك على أسلوبها ومحتواها\n{link}",
        category="channel_exploration_invites",
        marketing_angle="self_evaluation",
        tone="professional",
        length="short",
        context=("general", "technical_analysis", "educational"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="exp_05",
        text="قناة {destination_name} مناسبة ليك لو بتهتم بمجال {channel_topic}\n{link}",
        category="channel_exploration_invites",
        marketing_angle="topic_fit_explore",
        tone="informative",
        length="short",
        context=("gold", "forex", "crypto", "news", "educational", "technical_analysis"),
        required_variables=("destination_name", "channel_topic"),
    ),
    AdTemplateSpec(
        id="exp_06",
        text="ادخل شوف أسلوب الطرح الأول، ولو عجبك المحتوى خليك متابع\n{link}",
        category="channel_exploration_invites",
        marketing_angle="try_then_follow",
        tone="casual",
        length="short",
        context=("general", "community"),
    ),
    AdTemplateSpec(
        id="exp_07",
        text="قناة إضافية تستحق التجربة لو بتدور على تنوع في القراءات\n{link}",
        category="channel_exploration_invites",
        marketing_angle="diverse_reading",
        tone="informative",
        length="short",
        context=("general",),
    ),
    AdTemplateSpec(
        id="exp_08",
        text="لو عندك دقيقة فاضية، بص على القناة دي وشوف طريقتها\n{link}",
        category="channel_exploration_invites",
        marketing_angle="quick_peek",
        tone="casual",
        length="short",
        context=("general",),
    ),
    AdTemplateSpec(
        id="exp_09",
        text="ادخل استكشف محتوى {destination_name} لو بتدور على طرح مرتب وواضح\n{link}",
        category="channel_exploration_invites",
        marketing_angle="open_exploration",
        tone="warm",
        length="short",
        context=("general", "educational"),
        required_variables=("destination_name",),
    ),

    # ------------------------------------------------------------------
    # 14. Beginner-Friendly Invitations - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="beg_01",
        text="لو لسه في البداية وعايز تفهم الأسواق ببساطة، المكان ده مناسب\n{link}",
        category="beginner_friendly_invites",
        marketing_angle="beginner_trading_welcome",
        tone="warm",
        length="short",
        context=("beginners", "educational", "general_trading", "forex"),
    ),
    AdTemplateSpec(
        id="beg_02",
        text="شرح واضح بدون مصطلحات معقدة عشان تبدأ تفهم حركة السوق صح\n{link}",
        category="beginner_friendly_invites",
        marketing_angle="jargon_free_trading",
        tone="friendly",
        length="short",
        context=("beginners", "educational", "general_trading"),
    ),
    AdTemplateSpec(
        id="beg_03",
        text="بداية هادية ومنظمة لأي حد حابب يتعلم أساسيات التداول خطوة بخطوة\n{link}",
        category="beginner_friendly_invites",
        marketing_angle="structured_start",
        tone="informative",
        length="short",
        context=("beginners", "educational", "general_trading"),
    ),
    AdTemplateSpec(
        id="beg_04",
        text="لو حاسس إن الشارت معقد، {destination_name} بتشرح الفكرة بأسلوب سهل\n{link}",
        category="beginner_friendly_invites",
        marketing_angle="simplify_charts",
        tone="warm",
        length="short",
        context=("beginners", "educational", "technical_analysis"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="beg_05",
        text="مخصص للي عايز يبدأ يتعلم بالراحة ويبعد عن التشتت والعشوائية\n{link}",
        category="beginner_friendly_invites",
        marketing_angle="calm_learning",
        tone="casual",
        length="short",
        context=("general", "beginners", "educational"),
    ),
    AdTemplateSpec(
        id="beg_06",
        text="أهم المفاهيم الأساسية اللي محتاجها في بدايتك متجمعة ومشروحة هنا\n{link}",
        category="beginner_friendly_invites",
        marketing_angle="essentials_guide",
        tone="informative",
        length="short",
        context=("general", "beginners", "educational"),
    ),
    AdTemplateSpec(
        id="beg_07",
        text="مكان مريح للمبتدئين يقرأوا فيه أساسيات إدارة المخاطر وفهم الأسواق\n{link}",
        category="beginner_friendly_invites",
        marketing_angle="safe_learning_space",
        tone="warm",
        length="short",
        context=("beginners", "educational", "general_trading"),
    ),
    AdTemplateSpec(
        id="beg_08",
        text="لو بتبدأ رحلتك في الفوركس، القناة دي بتسهل عليك الفهم\n{link}",
        category="beginner_friendly_invites",
        marketing_angle="forex_beginners",
        tone="friendly",
        length="short",
        context=("beginners", "forex", "educational"),
    ),
    AdTemplateSpec(
        id="beg_09",
        text="اتعلم الأساسيات بهدوء من شروحات قصيرة ومباشرة للمبتدئين من هنا\n{link}",
        category="beginner_friendly_invites",
        marketing_angle="interactive_basics",
        tone="friendly",
        length="short",
        context=("general", "beginners", "educational"),
    ),

    # ------------------------------------------------------------------
    # 15. Friendly Casual Recommendations - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="cas_01",
        text="لو بتتابع السوق بشكل عام، القناة دي ممكن تهمك جداً\n{link}",
        category="friendly_casual_recs",
        marketing_angle="casual_market_pointer",
        tone="casual",
        length="ultra_short",
        context=("general_trading", "forex", "gold", "news"),
    ),
    AdTemplateSpec(
        id="cas_02",
        text="قعدة هادية على الشارت وكلام مفهوم، بص على القناة دي\n{link}",
        category="friendly_casual_recs",
        marketing_angle="relaxed_chart_vibe",
        tone="casual",
        length="short",
        context=("technical_analysis", "general_trading", "gold", "forex"),
    ),
    AdTemplateSpec(
        id="cas_03",
        text="لو معاك دقيقة، طلة سريعة على {destination_name} ممكن تعجبك جداً\n{link}",
        category="friendly_casual_recs",
        marketing_angle="friendly_nudge",
        tone="casual",
        length="short",
        context=("general",),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="cas_04",
        text="للي بيحبوا القنوات الرايقة في {channel_topic}، جربوا تتابعوا هنا\n{link}",
        category="friendly_casual_recs",
        marketing_angle="chill_niche",
        tone="casual",
        length="short",
        context=("gold", "forex", "crypto", "news", "general_trading"),
        required_variables=("channel_topic",),
    ),
    AdTemplateSpec(
        id="cas_05",
        text="حبيت أسيبلكم الرابط ده هنا يمكن يطلع مناسب لاهتماماتكم الشخصية\n{link}",
        category="friendly_casual_recs",
        marketing_angle="light_drop",
        tone="warm",
        length="short",
        context=("general",),
    ),
    AdTemplateSpec(
        id="cas_06",
        text="قناة طريقتها خفيفة ومحتواها عملي ومنظم، تقدر تشوفها من هنا\n{link}",
        category="friendly_casual_recs",
        marketing_angle="approachable_channel",
        tone="friendly",
        length="short",
        context=("general",),
    ),
    AdTemplateSpec(
        id="cas_07",
        text="من غير رغي كتير، {destination_name} فيها محتوى لطيف يستاهل المتابعة\n{link}",
        category="friendly_casual_recs",
        marketing_angle="no_fluff_casual",
        tone="casual",
        length="short",
        context=("general", "general_trading"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="cas_08",
        text="شوف القناة دي وقت فراغك، محتواها خفيف ومفيد لمتابعي تليجرام\n{link}",
        category="friendly_casual_recs",
        marketing_angle="leisure_check",
        tone="friendly",
        length="short",
        context=("general",),
    ),
    AdTemplateSpec(
        id="cas_09",
        text="لو بتتابع {channel_name}، غالباً هيعجبك الطرح الهادي في {destination_name}\n{link}",
        category="friendly_casual_recs",
        marketing_angle="tone_affinity",
        tone="warm",
        length="short",
        context=("general", "gold", "forex", "news", "general_trading"),
        required_variables=("channel_name", "destination_name"),
    ),

    # ------------------------------------------------------------------
    # 16. Direct & Extremely Short Invitations - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="dir_01",
        text="محتوى متخصص للمهتمين بالتداول والتحليل وتقدر تتابعه من هنا\n{link}",
        category="direct_short_invites",
        marketing_angle="direct_trading_value",
        tone="direct",
        length="ultra_short",
        context=("general_trading", "technical_analysis", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="dir_02",
        text="كل منشورات {destination_name} المرتبة هتلاقيها متجمعة في الرابط ده\n{link}",
        category="direct_short_invites",
        marketing_angle="direct_channel_link",
        tone="direct",
        length="ultra_short",
        context=("general", "general_trading", "gold", "forex", "news"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="dir_03",
        text="لو مهتم بمتابعة الفوركس والأسواق بشكل عملي، شوف هنا\n{link}",
        category="direct_short_invites",
        marketing_angle="direct_forex",
        tone="direct",
        length="ultra_short",
        context=("forex", "general_trading"),
    ),
    AdTemplateSpec(
        id="dir_04",
        text="رابط مباشر لقناة متخصصة في قراءة الأسواق ومتابعة الأخبار الاقتصادية\n{link}",
        category="direct_short_invites",
        marketing_angle="direct_news_link",
        tone="direct",
        length="ultra_short",
        context=("news", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="dir_05",
        text="تابع التحليلات والملخصات المختصرة عبر قناة {destination_name} من هنا\n{link}",
        category="direct_short_invites",
        marketing_angle="direct_analysis_follow",
        tone="direct",
        length="ultra_short",
        context=("technical_analysis", "general_trading", "gold", "forex"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="dir_06",
        text="للمهتمين بمتابعة الذهب وحركة الأسعار بهدوء، تفضل من هنا\n{link}",
        category="direct_short_invites",
        marketing_angle="direct_gold",
        tone="direct",
        length="ultra_short",
        context=("gold", "forex"),
    ),
    AdTemplateSpec(
        id="dir_07",
        text="دخول مباشر للاطلاع على محتوى {destination_name} ومتابعة منشوراتها هنا\n{link}",
        category="direct_short_invites",
        marketing_angle="direct_access",
        tone="direct",
        length="ultra_short",
        context=("general",),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="dir_08",
        text="قناة مباشرة ومرتبة بدون إطالة أو تشتيت، تفضل بالاطلاع هنا\n{link}",
        category="direct_short_invites",
        marketing_angle="clean_direct",
        tone="direct",
        length="ultra_short",
        context=("general",),
    ),
    AdTemplateSpec(
        id="dir_09",
        text="متابعة سريعة لآخر موضوعات {channel_topic} عبر الرابط المباشر ده\n{link}",
        category="direct_short_invites",
        marketing_angle="direct_topic",
        tone="direct",
        length="ultra_short",
        context=("gold", "forex", "crypto", "news", "technical_analysis"),
        required_variables=("channel_topic",),
    ),

    # ------------------------------------------------------------------
    # 17. Professional & Trustworthy Announcements - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="pro_01",
        text="تحليل موضوعي ومنظم لحركة السوق بعيداً عن الوعود المبالغ فيها\n{link}",
        category="professional_trustworthy",
        marketing_angle="realism_trust",
        tone="professional",
        length="short",
        context=("technical_analysis", "general_trading", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="pro_02",
        text="منهجية واضحة في قراءة الشارت تركز على الانضباط قبل التوقعات\n{link}",
        category="professional_trustworthy",
        marketing_angle="discipline_focus",
        tone="professional",
        length="short",
        context=("technical_analysis", "educational", "general_trading"),
    ),
    AdTemplateSpec(
        id="pro_03",
        text="قناة {destination_name} تركز على الوضوح وعرض الفكرة التحليلية كاملة\n{link}",
        category="professional_trustworthy",
        marketing_angle="clear_analysis",
        tone="professional",
        length="short",
        context=("technical_analysis", "general_trading", "gold", "forex"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="pro_04",
        text="محتوى احترافي متوازن يجمع بين التحليل الفني وإدارة المخاطر\n{link}",
        category="professional_trustworthy",
        marketing_angle="balanced_trading",
        tone="professional",
        length="short",
        context=("technical_analysis", "educational", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="pro_05",
        text="للباحثين عن طرح رصين ومهني في متابعة الأسواق والأخبار هنا\n{link}",
        category="professional_trustworthy",
        marketing_angle="serious_audience",
        tone="professional",
        length="short",
        context=("general_trading", "forex", "gold", "news"),
    ),
    AdTemplateSpec(
        id="pro_06",
        text="قراءة دقيقة للمستويات السعرية بأسلوب هادئ يحترم عقل المتداول\n{link}",
        category="professional_trustworthy",
        marketing_angle="respectful_analysis",
        tone="analytical",
        length="short",
        context=("technical_analysis", "gold", "forex"),
    ),
    AdTemplateSpec(
        id="pro_07",
        text="طرح منظم ومباشر في {destination_name} يركز على المعلومة الواضحة فقط\n{link}",
        category="professional_trustworthy",
        marketing_angle="clear_presentation",
        tone="professional",
        length="short",
        context=("general", "news"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="pro_08",
        text="قراءة مهنية لحركة الأسواق تعتمد على المعطيات والبيانات والشارت فقط\n{link}",
        category="professional_trustworthy",
        marketing_angle="data_driven",
        tone="analytical",
        length="short",
        context=("technical_analysis", "news", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="pro_09",
        text="لجمهور {channel_name}، نشارككم قناة تهتم بالوضوح وجودة المحتوى\n{link}",
        category="professional_trustworthy",
        marketing_angle="professional_share",
        tone="professional",
        length="short",
        context=("general", "general_trading", "technical_analysis", "news"),
        required_variables=("channel_name",),
    ),

    # ------------------------------------------------------------------
    # 18. Special Occasions & Genuine Milestones (verified_milestone / verified_event) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="mil_01",
        text="بمناسبة {milestone}، حابين نشارككم محتوى {destination_name} بكل ترحيب\n{link}",
        category="special_occasions_milestones",
        marketing_angle="verified_milestone",
        tone="warm",
        length="short",
        context=("general", "community"),
        required_variables=("milestone", "destination_name"),
        urgency_type="verified_milestone",
    ),
    AdTemplateSpec(
        id="mil_02",
        text="مع وصولنا لمحطة {milestone}، نرحب بانضمام متابعين جدد لقناتنا\n{link}",
        category="special_occasions_milestones",
        marketing_angle="verified_milestone",
        tone="warm",
        length="short",
        context=("general", "community"),
        required_variables=("milestone",),
        urgency_type="verified_milestone",
    ),
    AdTemplateSpec(
        id="mil_03",
        text="بمناسبة {milestone}، نشارككم خطوة جديدة في محتوى {destination_name}\n{link}",
        category="special_occasions_milestones",
        marketing_angle="verified_milestone",
        tone="professional",
        length="short",
        context=("general", "general_trading"),
        required_variables=("milestone", "destination_name"),
        urgency_type="verified_milestone",
    ),
    AdTemplateSpec(
        id="mil_04",
        text="بمناسبة {event}، خصصنا متابعة إضافية وأفكاراً مرتبة عبر القناة\n{link}",
        category="special_occasions_milestones",
        marketing_angle="verified_occasion",
        tone="warm",
        length="short",
        context=("general", "news", "community"),
        required_variables=("event",),
        urgency_type="verified_event",
    ),
    AdTemplateSpec(
        id="mil_05",
        text="احتفالاً بـ {milestone}، يسعدنا وجودكم معنا في {destination_name} هنا\n{link}",
        category="special_occasions_milestones",
        marketing_angle="verified_milestone",
        tone="warm",
        length="short",
        context=("community", "general"),
        required_variables=("milestone", "destination_name"),
        urgency_type="verified_milestone",
    ),
    AdTemplateSpec(
        id="mil_06",
        text="سعداء بوصول {destination_name} إلى {milestone} ونرحب بكل مهتم معنا\n{link}",
        category="special_occasions_milestones",
        marketing_angle="community_growth",
        tone="warm",
        length="short",
        context=("community", "general"),
        required_variables=("destination_name", "milestone"),
        urgency_type="verified_milestone",
    ),
    AdTemplateSpec(
        id="mil_07",
        text="مع محطة {milestone}، تقدر تتابع التحديثات والمحتوى في {destination_name} هنا\n{link}",
        category="special_occasions_milestones",
        marketing_angle="verified_milestone_updates",
        tone="friendly",
        length="short",
        context=("general", "general_trading"),
        required_variables=("milestone", "destination_name"),
        urgency_type="verified_milestone",
    ),
    AdTemplateSpec(
        id="mil_08",
        text="مناسبة خاصة لتوجيه الشكر لمتابعي {channel_name} ومشاركة {milestone}\n{link}",
        category="special_occasions_milestones",
        marketing_angle="verified_occasion",
        tone="warm",
        length="short",
        context=("community", "general"),
        required_variables=("channel_name", "milestone"),
        urgency_type="verified_milestone",
    ),
    AdTemplateSpec(
        id="mil_09",
        text="بمناسبة {event}، نشارككم تغطية وملاحظات مرتبة في {destination_name}\n{link}",
        category="special_occasions_milestones",
        marketing_angle="verified_occasion",
        tone="informative",
        length="short",
        context=("news", "general"),
        required_variables=("event", "destination_name"),
        urgency_type="verified_event",
    ),

    # ------------------------------------------------------------------
    # 19. Questions That Naturally Encourage Curiosity - 14 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="q_01",
        text="بتتابع تحركات الذهب الفترة دي؟ ممكن يهمك اللي بيتنشر هنا\n{link}",
        category="curiosity_questions",
        marketing_angle="gold_question",
        tone="curious",
        length="short",
        context=("gold", "forex"),
    ),
    AdTemplateSpec(
        id="q_02",
        text="بتدور على قناة بتشرح السوق ببساطة ومن غير ضوضاء؟ شوف هنا\n{link}",
        category="curiosity_questions",
        marketing_angle="simplicity_question",
        tone="curious",
        length="short",
        context=("educational", "beginners", "general_trading", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="q_03",
        text="جربت تتابع التحليل الهادئ قبل ما تاخد قرارك في السوق؟\n{link}",
        category="curiosity_questions",
        marketing_angle="reflection_question",
        tone="analytical",
        length="short",
        context=("technical_analysis", "general_trading", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="q_04",
        text="عايز مصدر واحد يلخصلك أهم أخبار الاقتصاد وتأثيرها على العملات؟\n{link}",
        category="curiosity_questions",
        marketing_angle="convenience_news_question",
        tone="curious",
        length="short",
        context=("forex", "news"),
    ),
    AdTemplateSpec(
        id="q_05",
        text="إيه رأيك تشوف قراءة الشارت في {destination_name} وتحكم بنفسك؟\n{link}",
        category="curiosity_questions",
        marketing_angle="invite_chart_opinion",
        tone="friendly",
        length="short",
        context=("technical_analysis", "general_trading", "gold", "forex"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="q_06",
        text="محتاج تفهم حركة {channel_topic} أوضح من غير تعقيد؟ تفضل هنا\n{link}",
        category="curiosity_questions",
        marketing_angle="topic_clarity_question",
        tone="curious",
        length="short",
        context=("gold", "forex", "crypto", "news", "technical_analysis", "educational"),
        required_variables=("channel_topic",),
    ),
    AdTemplateSpec(
        id="q_07",
        text="لسه بتتوه وسط أخبار السوق الكتير ومش لاقي ملخص مرتب؟\n{link}",
        category="curiosity_questions",
        marketing_angle="news_pain_question",
        tone="casual",
        length="short",
        context=("news", "beginners", "general_trading"),
    ),
    AdTemplateSpec(
        id="q_08",
        text="لاحظت الفرق لما تتابع الشارت بخطة واضحة وإدارة مخاطرة هادية؟\n{link}",
        category="curiosity_questions",
        marketing_angle="discipline_question",
        tone="analytical",
        length="short",
        context=("technical_analysis", "educational", "general_trading"),
    ),
    AdTemplateSpec(
        id="q_09",
        text="مهتم تضيف قناة منظمة ومفيدة لقائمة متابعاتك على تليجرام؟\n{link}",
        category="curiosity_questions",
        marketing_angle="list_addition_question",
        tone="friendly",
        length="short",
        context=("general", "community"),
    ),
    AdTemplateSpec(
        id="q_10",
        text="بتدور على محتوى واضح ومرتب بعيداً عن الزحمة والتكرار؟ بص هنا\n{link}",
        category="curiosity_questions",
        marketing_angle="general_clarity_question",
        tone="curious",
        length="short",
        context=("general",),
    ),
    AdTemplateSpec(
        id="q_11",
        text="إيه رأيك تاخد نظرة على {destination_name} وتشوف لو محتواها يناسبك؟\n{link}",
        category="curiosity_questions",
        marketing_angle="general_opinion_question",
        tone="friendly",
        length="short",
        context=("general",),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="q_12",
        text="بتحب القنوات اللي بتدخل في المفيد على طول من غير إطالة؟\n{link}",
        category="curiosity_questions",
        marketing_angle="concise_preference_question",
        tone="casual",
        length="short",
        context=("general",),
    ),
    AdTemplateSpec(
        id="q_13",
        text="عايز تتابع مستويات الذهب والأزواج الرئيسية بأسلوب أهدى وأوضح؟\n{link}",
        category="curiosity_questions",
        marketing_angle="gold_forex_question",
        tone="curious",
        length="short",
        context=("gold", "forex"),
    ),
    AdTemplateSpec(
        id="q_14",
        text="حابب تعرف تأثير بيانات التضخم والفائدة على السوق من مصدر مرتب؟\n{link}",
        category="curiosity_questions",
        marketing_angle="macro_data_question",
        tone="curious",
        length="short",
        context=("news", "forex", "gold"),
    ),
]


AD_TEMPLATE_LIBRARY: List[AdTemplateSpec] = list(_RAW_TEMPLATE_SPECS)
TEMPLATE_BY_ID: Dict[str, AdTemplateSpec] = {t.id: t for t in AD_TEMPLATE_LIBRARY}
ALL_TEMPLATE_CATEGORIES: List[str] = sorted({t.category for t in AD_TEMPLATE_LIBRARY})


def get_library_stats() -> Dict[str, object]:
    """Return summary diagnostics of the built-in template library."""
    by_category: Dict[str, int] = {}
    word_counts: List[int] = []
    for t in AD_TEMPLATE_LIBRARY:
        by_category[t.category] = by_category.get(t.category, 0) + 1
        word_counts.append(count_ad_words(t.text))
    return {
        "total_templates": len(AD_TEMPLATE_LIBRARY),
        "categories_count": len(by_category),
        "by_category": by_category,
        "min_words_raw": min(word_counts) if word_counts else 0,
        "max_words_raw": max(word_counts) if word_counts else 0,
    }
