# -*- coding: utf-8 -*-
"""
AutoTele Advanced Human-Like Advertisement Template Library
==========================================================
Contains 171+ genuinely distinct, short (8-15 words), human-sounding Arabic
advertisement templates distributed across 19 marketing angles with full
metadata, strict length/line counters, and credibility guards.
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
    # Also strip unresolved link placeholders if counted before formatting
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
            # Estimate soft wrapping at ~58 chars
            total += max(1, (len(s) + max_chars_per_line - 1) // max_chars_per_line)
    return total


def shorten_entity_name(name: Optional[str], max_words: int = 3, max_chars: int = 26) -> str:
    """
    Clean and shorten long channel/destination names naturally without cutting words.
    Strips emojis/decorative symbols first, then caps to `max_words` and `max_chars`.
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
    """Normalize Arabic text into comparable root-ish word tokens for similarity checks."""
    body = strip_urls_and_tags(text).lower()
    # Normalize alef, teh marbuta, alef maksura, remove diacritics
    body = re.sub(r"[\u064B-\u065F\u0670]", "", body)
    body = re.sub(r"[أإآ]", "ا", body)
    body = body.replace("ى", "ي").replace("ة", "ه")
    tokens = _WORD_TOKEN_RE.findall(body)
    return tokens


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
    urgency_type: str = "none"  # none | verified_free | verified_offer | verified_event | verified_milestone
    enabled: bool = True


# ============================================================================
# 171 Genuinely Diverse Arabic Templates Across 19 Marketing Angles
# Strict Compliance:
#   - Every template body is 8-12 words (stays <= 15 words even with variables)
#   - 1 body line + {link} on separate final line (renders in 2 lines)
#   - Zero fabricated seats, countdowns, guaranteed profits, or fake stats
# ============================================================================

_RAW_TEMPLATE_SPECS: List[AdTemplateSpec] = [
    # ------------------------------------------------------------------
    # 1. Free Access and Generosity (free_access_generosity) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="free_01",
        text="النهارده حابين نشارككم مصدر مفيد ومجاني بالكامل لمتابعة السوق\n{link}",
        category="free_access_generosity",
        marketing_angle="free_sharing",
        tone="warm",
        length="short",
        context=("general", "gold", "forex", "crypto", "general_trading"),
        urgency_type="verified_free",
    ),
    AdTemplateSpec(
        id="free_02",
        text="متاح حالياً دخول مجاني لمتابعة التحديثات اليومية في {destination_name}\n{link}",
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
        text="تقدر تتابع المحتوى اليومي في القناة دي مجاناً بدون شروط\n{link}",
        category="free_access_generosity",
        marketing_angle="open_generosity",
        tone="casual",
        length="short",
        context=("general", "educational", "beginners"),
        urgency_type="verified_free",
    ),
    AdTemplateSpec(
        id="free_04",
        text="فتحنا الوصول المجاني للمحتوى اليوم عشان الكل يستفيد من المتابعة\n{link}",
        category="free_access_generosity",
        marketing_angle="free_access",
        tone="warm",
        length="short",
        context=("general", "general_trading", "educational"),
        urgency_type="verified_free",
    ),
    AdTemplateSpec(
        id="free_05",
        text="مشاركة مجانية لمتابعي {channel_name} للاستفادة من التحليلات اليومية هنا\n{link}",
        category="free_access_generosity",
        marketing_angle="channel_gift_sharing",
        tone="warm",
        length="short",
        context=("general", "gold", "forex", "general_trading"),
        required_variables=("channel_name",),
        urgency_type="verified_free",
    ),
    AdTemplateSpec(
        id="free_06",
        text="كل المتابعة والشروحات في {destination_name} متاحة مجاناً للجميع حالياً\n{link}",
        category="free_access_generosity",
        marketing_angle="free_resources",
        tone="informative",
        length="short",
        context=("educational", "general_trading", "general"),
        required_variables=("destination_name",),
        urgency_type="verified_free",
    ),
    AdTemplateSpec(
        id="free_07",
        text="لو بتدور على متابعة مجانية ومرتبة للسوق بص على القناة\n{link}",
        category="free_access_generosity",
        marketing_angle="free_discovery",
        tone="casual",
        length="short",
        context=("general", "forex", "gold", "general_trading"),
        urgency_type="verified_free",
    ),
    AdTemplateSpec(
        id="free_08",
        text="محتوى يومي مجاني ومفتوح للجميع بدون أي اشتراك أو تعقيد\n{link}",
        category="free_access_generosity",
        marketing_angle="no_barrier_access",
        tone="direct",
        length="short",
        context=("general", "beginners", "educational"),
        urgency_type="verified_free",
    ),
    AdTemplateSpec(
        id="free_09",
        text="حابين نفتح قدامكم باب مجاني لمتابعة أهم قراءات السوق\n{link}",
        category="free_access_generosity",
        marketing_angle="free_sharing",
        tone="warm",
        length="short",
        context=("general", "gold", "forex", "technical_analysis"),
        urgency_type="verified_free",
    ),

    # ------------------------------------------------------------------
    # 2. Gifts and Unexpected Opportunities (gifts_unexpected_opportunities) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="gift_01",
        text="حاجة لطيفة حابين نهديها للمتابعين المهتمين بتطوير قراءتهم للسوق ❤️\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="audience_gift",
        tone="warm",
        length="short",
        context=("general", "educational", "general_trading"),
    ),
    AdTemplateSpec(
        id="gift_02",
        text="إضافة جديدة ومميزة حابين نشاركها كهدية بسيطة لمتابعي {channel_name}\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="channel_appreciation",
        tone="warm",
        length="short",
        context=("general", "general_trading", "gold", "forex"),
        required_variables=("channel_name",),
    ),
    AdTemplateSpec(
        id="gift_03",
        text="مفاجأة خفيفة للي بيحبوا يتابعوا الشارت والتحليلات الهادية كل يوم\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="pleasant_surprise",
        tone="casual",
        length="short",
        context=("technical_analysis", "gold", "forex", "general_trading"),
    ),
    AdTemplateSpec(
        id="gift_04",
        text="لقينا مصدر مرتب وحابين نسيبه ليكم هنا كإضافة مفيدة للجميع\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="unexpected_find",
        tone="friendly",
        length="short",
        context=("general", "community", "general_trading"),
    ),
    AdTemplateSpec(
        id="gift_05",
        text="فرصة كويسة تتعرف على محتوى {destination_name} وتاخد فكرة بنفسك\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="opportunity_preview",
        tone="friendly",
        length="short",
        context=("general", "general_trading", "educational"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="gift_06",
        text="حاجة غير متوقعة ومفيدة ممكن تفرق في متابعتك للسوق النهارده\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="unexpected_value",
        tone="curious",
        length="short",
        context=("general", "gold", "forex", "news"),
    ),
    AdTemplateSpec(
        id="gift_07",
        text="مشاركة خاصة لمتابعي {channel_name} فيها ملخصات وقراءات مرتبة للسوق\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="special_share",
        tone="warm",
        length="short",
        context=("general", "technical_analysis", "general_trading"),
        required_variables=("channel_name",),
    ),
    AdTemplateSpec(
        id="gift_08",
        text="صادفنا القناة دي النهارده وحسينا إنها إضافة كويسة تستحق المتابعة\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="serendipity",
        tone="casual",
        length="short",
        context=("general", "community"),
    ),
    AdTemplateSpec(
        id="gift_09",
        text="لو تحب تضيف مصدر تاني موثوق لقائمتك شوف الرابط ده\n{link}",
        category="gifts_unexpected_opportunities",
        marketing_angle="curated_addition",
        tone="friendly",
        length="short",
        context=("general", "general_trading", "gold", "forex"),
    ),

    # ------------------------------------------------------------------
    # 3. Temporary Offers & Genuine Limited-Time Access (temporary_offers) - 9 templates
    # Strictly gated by urgency_type="verified_offer" & required_variables=("offer",)
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="offer_01",
        text="متاح حالياً {offer} عبر {destination_name} تقدر تلحق تطلع عليه\n{link}",
        category="temporary_offers",
        marketing_angle="verified_limited_offer",
        tone="informative",
        length="short",
        context=("offer", "general"),
        required_variables=("offer", "destination_name"),
        urgency_type="verified_offer",
    ),
    AdTemplateSpec(
        id="offer_02",
        text="إتاحة مؤقتة الآن: {offer} متوفر للجميع من خلال الرابط التالي\n{link}",
        category="temporary_offers",
        marketing_angle="verified_limited_offer",
        tone="direct",
        length="short",
        context=("offer", "general"),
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
        context=("offer", "general"),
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
        context=("offer", "general"),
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
    # 4. Personal Recommendations (personal_recommendations) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="prec_01",
        text="قناة لاحظت إنها مرتبة وهادية في الطرح وحبيت أرشحها ليكم\n{link}",
        category="personal_recommendations",
        marketing_angle="authentic_recommendation",
        tone="warm",
        length="short",
        context=("general", "general_trading", "educational"),
    ),
    AdTemplateSpec(
        id="prec_02",
        text="حاجة حبيت أشاركها معاكم هنا، يمكن تفيد حد فيكم ❤️\n{link}",
        category="personal_recommendations",
        marketing_angle="thoughtful_share",
        tone="warm",
        length="short",
        context=("general", "community", "general_trading"),
    ),
    AdTemplateSpec(
        id="prec_03",
        text="أسلوب الشرح في {destination_name} بسيط وواضح ويستاهل تاخد منه فكرة\n{link}",
        category="personal_recommendations",
        marketing_angle="style_praise",
        tone="friendly",
        length="short",
        context=("educational", "general_trading", "general"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="prec_04",
        text="بصراحة محتواهم بعيد عن المبالغة وده اللي خلاني أرشحه ليكم هنا\n{link}",
        category="personal_recommendations",
        marketing_angle="credibility_endorsement",
        tone="casual",
        length="short",
        context=("general", "general_trading", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="prec_05",
        text="لو بتفضل القنوات العملية اللي بتتكلم في المفيد بس شوف القناة\n{link}",
        category="personal_recommendations",
        marketing_angle="practical_filter",
        tone="casual",
        length="short",
        context=("general", "forex", "gold", "general_trading"),
    ),
    AdTemplateSpec(
        id="prec_06",
        text="رشحلي حد {destination_name} مؤخراً ومحتواهم طلع منظم ومفيد جداً\n{link}",
        category="personal_recommendations",
        marketing_angle="peer_endorsement",
        tone="friendly",
        length="short",
        context=("general", "community", "educational"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="prec_07",
        text="من القنوات القليلة اللي بتحترم وقت المتابع ومبتكترش كلام فاضي\n{link}",
        category="personal_recommendations",
        marketing_angle="respect_time",
        tone="direct",
        length="short",
        context=("general", "general_trading", "news"),
    ),
    AdTemplateSpec(
        id="prec_08",
        text="بما إننا مهتمين بمجال {channel_topic}، حبيت أشارككم القناة اللطيفة دي\n{link}",
        category="personal_recommendations",
        marketing_angle="topic_aligned_rec",
        tone="warm",
        length="short",
        context=("gold", "forex", "crypto", "educational", "technical_analysis", "general_trading"),
        required_variables=("channel_topic",),
    ),
    AdTemplateSpec(
        id="prec_09",
        text="لو مكانك وبدور على محتوى هادي ومفهوم كنت هبدأ هنا\n{link}",
        category="personal_recommendations",
        marketing_angle="honest_suggestion",
        tone="casual",
        length="short",
        context=("beginners", "educational", "general"),
    ),

    # ------------------------------------------------------------------
    # 5. Curiosity and Discovery (curiosity_discovery) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="cur_01",
        text="في زاوية مختلفة لمتابعة حركة السوق ممكن تستكشفها من هنا\n{link}",
        category="curiosity_discovery",
        marketing_angle="fresh_perspective",
        tone="curious",
        length="short",
        context=("technical_analysis", "forex", "gold", "general_trading"),
    ),
    AdTemplateSpec(
        id="cur_02",
        text="معلومة حلوة ومختصرة لفتت انتباهي وحبيت أشاركها معاكم في القناة\n{link}",
        category="curiosity_discovery",
        marketing_angle="interesting_find",
        tone="warm",
        length="ultra_short",
        context=("general", "educational", "general_trading"),
    ),
    AdTemplateSpec(
        id="cur_03",
        text="جرب تبص على آخر منشور نزل هناك، الفكرة تستحق القراءة\n{link}",
        category="curiosity_discovery",
        marketing_angle="content_peek",
        tone="casual",
        length="short",
        context=("general", "educational", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="cur_04",
        text="أحياناً فكرة واحدة مرتبة بتوضحلك الصورة كلها، شوف القناة دي\n{link}",
        category="curiosity_discovery",
        marketing_angle="clarity_insight",
        tone="informative",
        length="short",
        context=("educational", "technical_analysis", "general"),
    ),
    AdTemplateSpec(
        id="cur_05",
        text="فيه محتوى لسه نازل في {destination_name} ممكن يجاوب على أسئلتك\n{link}",
        category="curiosity_discovery",
        marketing_angle="discovery_prompt",
        tone="curious",
        length="short",
        context=("general", "educational", "beginners"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="cur_06",
        text="نظرة سريعة على القناة دي ممكن تضيفلك طريقة تفكير جديدة\n{link}",
        category="curiosity_discovery",
        marketing_angle="new_mindset",
        tone="friendly",
        length="short",
        context=("general", "technical_analysis", "general_trading"),
    ),
    AdTemplateSpec(
        id="cur_07",
        text="ناس كتير بتدور على المصادر الهادية دي ومش بتوصلها بسهولة 👇\n{link}",
        category="curiosity_discovery",
        marketing_angle="hidden_gem",
        tone="curious",
        length="short",
        context=("general", "community", "general_trading"),
    ),
    AdTemplateSpec(
        id="cur_08",
        text="شوف طريقة تناولهم لتفاصيل {channel_topic}، أسلوبهم مختلف فعلاً عن المعتاد\n{link}",
        category="curiosity_discovery",
        marketing_angle="distinctive_approach",
        tone="curious",
        length="short",
        context=("gold", "forex", "crypto", "technical_analysis", "general_trading"),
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
    # 6. Educational Content & Useful Info (educational_content) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="edu_01",
        text="للمهتمين بتعلم الفوركس وفهم الأسواق، فيه محتوى تعليمي مفيد هنا\n{link}",
        category="educational_content",
        marketing_angle="educational_value",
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
        context=("educational", "beginners", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="edu_03",
        text="لو حابب تفهم سبب حركة السعر مش مجرد متابعتها، ادخل هنا\n{link}",
        category="educational_content",
        marketing_angle="deep_understanding",
        tone="analytical",
        length="short",
        context=("educational", "technical_analysis", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="edu_04",
        text="ملاحظات تعليمية يومية تساعدك ترتب قراراتك في التداول بشكل أهدى\n{link}",
        category="educational_content",
        marketing_angle="structured_learning",
        tone="informative",
        length="short",
        context=("educational", "general_trading", "beginners"),
    ),
    AdTemplateSpec(
        id="edu_05",
        text="محتوى تعليمي مركز في {destination_name} يشرح الأساسيات خطوة بخطوة\n{link}",
        category="educational_content",
        marketing_angle="step_by_step",
        tone="informative",
        length="short",
        context=("educational", "beginners"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="edu_06",
        text="دروس قصيرة وأمثلة حية على الشارت لكل اللي حابب يتعلم صح\n{link}",
        category="educational_content",
        marketing_angle="chart_examples",
        tone="friendly",
        length="short",
        context=("educational", "technical_analysis", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="edu_07",
        text="كل يوم معلومة تطبيقية قصيرة عن التحليل وإدارة رأس المال هنا\n{link}",
        category="educational_content",
        marketing_angle="daily_bite_sized",
        tone="professional",
        length="short",
        context=("educational", "general_trading", "beginners"),
    ),
    AdTemplateSpec(
        id="edu_08",
        text="فهم أساسيات {channel_topic} بشكل سليم بيوفر عليك أخطاء كتير، اقرأ هنا\n{link}",
        category="educational_content",
        marketing_angle="avoid_mistakes",
        tone="informative",
        length="short",
        context=("educational", "gold", "forex", "crypto", "technical_analysis"),
        required_variables=("channel_topic",),
    ),
    AdTemplateSpec(
        id="edu_09",
        text="محتوى متخصص للمهتمين بتعلم التحليل الفني وقراءة السيولة بوضوح\n{link}",
        category="educational_content",
        marketing_angle="technical_education",
        tone="analytical",
        length="short",
        context=("educational", "technical_analysis", "forex", "gold"),
    ),

    # ------------------------------------------------------------------
    # 7. Gold and Forex Market Updates (gold_forex_updates) - 9 templates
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
        text="كل جديد في حركة الفوركس والذهب هتلاقيه متابع أول بأول هنا\n{link}",
        category="gold_forex_updates",
        marketing_angle="market_coverage",
        tone="informative",
        length="short",
        context=("gold", "forex", "general_trading"),
    ),
    AdTemplateSpec(
        id="gf_03",
        text="قراءة يومية هادية لمستويات الذهب والأزواج الرئيسية بدون ضجيج\n{link}",
        category="gold_forex_updates",
        marketing_angle="calm_analysis",
        tone="analytical",
        length="short",
        context=("gold", "forex", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="gf_04",
        text="لو بتتابع الذهب والعملات لحظة بلحظة، القناة دي هتفيدك جداً\n{link}",
        category="gold_forex_updates",
        marketing_angle="active_tracking",
        tone="friendly",
        length="short",
        context=("gold", "forex"),
    ),
    AdTemplateSpec(
        id="gf_05",
        text="تحديثات مستمرة على XAUUSD وأهم مستويات السيولة اليومية في {destination_name}\n{link}",
        category="gold_forex_updates",
        marketing_angle="gold_levels",
        tone="analytical",
        length="short",
        context=("gold", "technical_analysis"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="gf_06",
        text="متابعة منظمة لافتتاح الجلسات وتحركات العملات الرئيسية تقدر تشوفها هنا\n{link}",
        category="gold_forex_updates",
        marketing_angle="session_tracking",
        tone="professional",
        length="short",
        context=("forex", "gold", "news"),
    ),
    AdTemplateSpec(
        id="gf_07",
        text="رصد واضح لمناطق الاهتمام على الذهب والعملات بعيد عن العشوائية\n{link}",
        category="gold_forex_updates",
        marketing_angle="key_zones",
        tone="analytical",
        length="short",
        context=("gold", "forex", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="gf_08",
        text="عشان متتشتتش بين قنوات كتير، متابعة الفوركس والذهب متجمعة هنا\n{link}",
        category="gold_forex_updates",
        marketing_angle="consolidated_updates",
        tone="casual",
        length="short",
        context=("gold", "forex", "general_trading"),
    ),
    AdTemplateSpec(
        id="gf_09",
        text="لمتابعي {channel_name} المهتمين بتحركات الذهب، ده مصدر إضافي مرتب ليكم\n{link}",
        category="gold_forex_updates",
        marketing_angle="channel_gold_rec",
        tone="warm",
        length="short",
        context=("gold", "forex"),
        required_variables=("channel_name",),
    ),

    # ------------------------------------------------------------------
    # 8. Economic News & Upcoming Market Events (economic_news_events) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="news_01",
        text="متابعة سريعة لأهم البيانات الاقتصادية وتأثيرها المباشر على حركة الأسواق\n{link}",
        category="economic_news_events",
        marketing_angle="macro_tracking",
        tone="informative",
        length="short",
        context=("news", "forex", "gold", "general_trading"),
    ),
    AdTemplateSpec(
        id="news_02",
        text="لو بتحب تعرف مواعيد الأخبار المؤثرة قبل ما السوق يتحرك، تابع هنا\n{link}",
        category="economic_news_events",
        marketing_angle="calendar_awareness",
        tone="friendly",
        length="short",
        context=("news", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="news_03",
        text="ملخص يومي واضح لأهم التقارير والبيانات الاقتصادية اللي بتهم المتداولين\n{link}",
        category="economic_news_events",
        marketing_angle="daily_briefing",
        tone="professional",
        length="short",
        context=("news", "forex", "gold", "general_trading"),
    ),
    AdTemplateSpec(
        id="news_04",
        text="قراءة مبسطة لرد فعل السوق مع الأخبار الاقتصادية المهمة من هنا\n{link}",
        category="economic_news_events",
        marketing_angle="news_reaction",
        tone="analytical",
        length="short",
        context=("news", "forex", "gold", "educational"),
    ),
    AdTemplateSpec(
        id="news_05",
        text="تغطية خاصة ومرتبة لأهم أحداث {event} وتأثيرها المتوقع على السوق\n{link}",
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
        text="بدل ما تدور في مواقع أخبار كتير، ملخص الاقتصاد هنا أول بأول\n{link}",
        category="economic_news_events",
        marketing_angle="news_digest",
        tone="casual",
        length="short",
        context=("news", "general_trading", "forex"),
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
        text="خليك متابع أخبار السوق المهمة وتفسيراتها العملية من مصدر واحد\n{link}",
        category="economic_news_events",
        marketing_angle="single_source_news",
        tone="direct",
        length="short",
        context=("news", "general_trading", "forex", "gold"),
    ),

    # ------------------------------------------------------------------
    # 9. Community and Belonging (community_belonging) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="comm_01",
        text="مجتمع هادي وراقي للمهتمين بالتداول ومشاركة الأفكار باحترام وتنظيم\n{link}",
        category="community_belonging",
        marketing_angle="healthy_community",
        tone="warm",
        length="short",
        context=("community", "general_trading", "general"),
    ),
    AdTemplateSpec(
        id="comm_02",
        text="التواجد وسط ناس بتفكر بعقلانية في السوق بيفرق جداً، شوف هنا\n{link}",
        category="community_belonging",
        marketing_angle="peer_mindset",
        tone="friendly",
        length="short",
        context=("community", "general_trading", "educational"),
    ),
    AdTemplateSpec(
        id="comm_03",
        text="مكان بيجتمع فيه متابعين السوق لمناقشة التحليلات وتبادل الخبرة بهدوء\n{link}",
        category="community_belonging",
        marketing_angle="discussion_hub",
        tone="warm",
        length="short",
        context=("community", "general_trading", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="comm_04",
        text="بنكبر سوا بمجتمع متوازن بيركز على الوعي والالتزام في التداول\n{link}",
        category="community_belonging",
        marketing_angle="shared_growth",
        tone="warm",
        length="short",
        context=("community", "general_trading", "beginners"),
    ),
    AdTemplateSpec(
        id="comm_05",
        text="لو بتحب المتابعة وسط ناس عندهم نفس اهتماماتك في السوق، نورنا\n{link}",
        category="community_belonging",
        marketing_angle="belonging_invite",
        tone="casual",
        length="short",
        context=("community", "general", "general_trading"),
    ),
    AdTemplateSpec(
        id="comm_06",
        text="بين مجتمع {channel_name} ومجتمع {destination_name} دايماً فيه إفادة متبادلة\n{link}",
        category="community_belonging",
        marketing_angle="community_bridge",
        tone="warm",
        length="short",
        context=("community", "general_trading", "general"),
        required_variables=("channel_name", "destination_name"),
    ),
    AdTemplateSpec(
        id="comm_07",
        text="انضم لبيئة نقاش محترمة بتهتم بالجودة قبل أي حاجة تانية\n{link}",
        category="community_belonging",
        marketing_angle="quality_environment",
        tone="professional",
        length="short",
        context=("community", "general_trading"),
    ),
    AdTemplateSpec(
        id="comm_08",
        text="مجموعة متابعة لطيفة لكل مهتم بمشاركة الرأي وقراءة السوق يومياً\n{link}",
        category="community_belonging",
        marketing_angle="friendly_circle",
        tone="friendly",
        length="short",
        context=("community", "general", "general_trading"),
    ),
    AdTemplateSpec(
        id="comm_09",
        text="لما تتابع وسط مجتمع فاهم ومنضبط رحلتك في السوق بتبقى أسهل\n{link}",
        category="community_belonging",
        marketing_angle="supportive_network",
        tone="warm",
        length="short",
        context=("community", "beginners", "general_trading"),
    ),

    # ------------------------------------------------------------------
    # 10. Sharing Knowledge for Free (sharing_knowledge_free) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="know_01",
        text="هدف القناة بسيط: نشر المعرفة وتبسيط مفاهيم السوق لكل مهتم\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="knowledge_mission",
        tone="informative",
        length="short",
        context=("educational", "general", "beginners", "general_trading"),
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
        text="أفكار وخلاصات تجربة متاحة للجميع عشان الكل يتعلم ويستفيد\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="experience_sharing",
        tone="warm",
        length="short",
        context=("educational", "community", "general_trading"),
    ),
    AdTemplateSpec(
        id="know_04",
        text="كل معلومة مفيدة بتتشارك صح بتختصر على غيرك طريق طويل، تفضل\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="knowledge_shortcut",
        tone="warm",
        length="short",
        context=("educational", "beginners", "general"),
    ),
    AdTemplateSpec(
        id="know_05",
        text="مشاركة خبرات وتجارب حقيقية في {destination_name} بدون أي تعقيد\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="practical_knowledge",
        tone="friendly",
        length="short",
        context=("educational", "general_trading"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="know_06",
        text="نشارك معاكم محتوى توعوي عن إدارة المخاطر وقراءة الشارت يومياً\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="risk_awareness",
        tone="informative",
        length="short",
        context=("educational", "technical_analysis", "beginners"),
    ),
    AdTemplateSpec(
        id="know_07",
        text="لو بتؤمن إن العلم في التداول هو الأساس، القناة دي ليك\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="education_first",
        tone="direct",
        length="short",
        context=("educational", "general_trading"),
    ),
    AdTemplateSpec(
        id="know_08",
        text="بوستات تعليمية سريعة بتوضح مفاهيم السوق بأسلوب سلس ومباشر\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="accessible_posts",
        tone="casual",
        length="short",
        context=("educational", "beginners", "general"),
    ),
    AdTemplateSpec(
        id="know_09",
        text="مكتبة منشورات مفيدة في مجال {channel_topic} متاحة للقراءة في أي وقت\n{link}",
        category="sharing_knowledge_free",
        marketing_angle="open_archive",
        tone="informative",
        length="short",
        context=("educational", "gold", "forex", "crypto", "technical_analysis"),
        required_variables=("channel_topic",),
    ),

    # ------------------------------------------------------------------
    # 11. New Content Announcements (new_content_announcements) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="new_01",
        text="تحديثات ومحتوى جديد بيتنشر يومياً في {destination_name}، تقدر تتابعه هنا\n{link}",
        category="new_content_announcements",
        marketing_angle="fresh_updates",
        tone="informative",
        length="short",
        context=("general", "general_trading", "news", "technical_analysis"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="new_02",
        text="نزلنا سلسلة شروحات وملاحظات جديدة على الشارت، شوفها من هنا\n{link}",
        category="new_content_announcements",
        marketing_angle="new_series",
        tone="friendly",
        length="short",
        context=("educational", "technical_analysis", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="new_03",
        text="محتوى جديد ومرتب بدأ ينزل بشكل دوري لمحبي القراءة الهادية للسوق\n{link}",
        category="new_content_announcements",
        marketing_angle="periodic_content",
        tone="warm",
        length="short",
        context=("general", "technical_analysis", "general_trading"),
    ),
    AdTemplateSpec(
        id="new_04",
        text="ضيفنا أقسام وموضوعات جديدة في القناة تهم كل متابع للسوق\n{link}",
        category="new_content_announcements",
        marketing_angle="content_expansion",
        tone="informative",
        length="short",
        context=("general", "general_trading", "educational"),
    ),
    AdTemplateSpec(
        id="new_05",
        text="لو بتحب تتابع المنشورات الجديدة أول بأول، القناة متحدثة يومياً هنا\n{link}",
        category="new_content_announcements",
        marketing_angle="fresh_feed",
        tone="casual",
        length="short",
        context=("general", "news", "gold", "forex"),
    ),
    AdTemplateSpec(
        id="new_06",
        text="مقالات سريعة وخرائط مستويات محدثة بتنزل باستمرار في {destination_name}\n{link}",
        category="new_content_announcements",
        marketing_angle="updated_charts",
        tone="analytical",
        length="short",
        context=("technical_analysis", "gold", "forex"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="new_07",
        text="حدثنا أسلوب العرض في القناة بملاحظات يومية مختصرة ومباشرة جداً\n{link}",
        category="new_content_announcements",
        marketing_angle="format_upgrade",
        tone="professional",
        length="short",
        context=("general", "general_trading"),
    ),
    AdTemplateSpec(
        id="new_08",
        text="منشورات جديدة لسه نازلة عن تنظيم المتابعة اليومية في الأسواق\n{link}",
        category="new_content_announcements",
        marketing_angle="recent_posts",
        tone="informative",
        length="short",
        context=("general_trading", "educational", "general"),
    ),
    AdTemplateSpec(
        id="new_09",
        text="تابع الإضافات الجديدة اللي بنجهزها الفترة دي عبر الرابط ده\n{link}",
        category="new_content_announcements",
        marketing_angle="upcoming_content",
        tone="friendly",
        length="short",
        context=("general", "community"),
    ),

    # ------------------------------------------------------------------
    # 12. Weekly and Daily Market Preparation (weekly_daily_market_prep) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="prep_01",
        text="خطة متابعة هادية ليوم {current_day} وأهم مستويات السوق من هنا\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="daily_prep",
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
        text="تجهيز يومي مرتب لأهم مناطق الاهتمام في السوق بدون تشتت\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="daily_levels",
        tone="professional",
        length="short",
        context=("technical_analysis", "gold", "forex"),
    ),
    AdTemplateSpec(
        id="prep_04",
        text="نظرة أسبوعية واضحة تساعدك ترتب أولوياتك ومتابعتك للشارت من بدري\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="weekly_roadmap",
        tone="analytical",
        length="short",
        context=("technical_analysis", "forex", "gold", "general_trading"),
    ),
    AdTemplateSpec(
        id="prep_05",
        text="ملخص صباحي مختصر يوضح حركة السوق المتوقعة قبل الافتتاحات المهمة\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="morning_brief",
        tone="informative",
        length="short",
        context=("forex", "gold", "news"),
    ),
    AdTemplateSpec(
        id="prep_06",
        text="متابعة يوم {current_day} في {destination_name} مرتبة وواضحة للمهتمين بالسوق\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="day_outlook",
        tone="informative",
        length="short",
        context=("gold", "forex", "general_trading"),
        required_variables=("current_day", "destination_name"),
    ),
    AdTemplateSpec(
        id="prep_07",
        text="ترتيب الشارت في بداية الأسبوع بيوفر عليك قرارات متسرعة كتير، شوف هنا\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="weekly_discipline",
        tone="educational",
        length="short",
        context=("technical_analysis", "educational", "general_trading"),
    ),
    AdTemplateSpec(
        id="prep_08",
        text="قائمة بأهم المستويات اللي تستحق المراقبة اليوم في الأسواق هنا\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="watchlist",
        tone="analytical",
        length="short",
        context=("gold", "forex", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="prep_09",
        text="ابدأ يومك في متابعة السوق بخطوات واضحة وقراءة منظمة من هنا\n{link}",
        category="weekly_daily_market_prep",
        marketing_angle="daily_routine",
        tone="warm",
        length="short",
        context=("general_trading", "forex", "gold"),
    ),

    # ------------------------------------------------------------------
    # 13. Invitations to Explore a Channel (channel_exploration_invites) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="exp_01",
        text="اكتشف قناة جديدة ممكن تضيف لمتابعتك اليومية في السوق\n{link}",
        category="channel_exploration_invites",
        marketing_angle="explore_invite",
        tone="friendly",
        length="ultra_short",
        context=("general", "general_trading", "gold", "forex"),
    ),
    AdTemplateSpec(
        id="exp_02",
        text="خد جولة سريعة في {destination_name} وشوف المحتوى بنفسك لو يناسبك\n{link}",
        category="channel_exploration_invites",
        marketing_angle="no_pressure_tour",
        tone="casual",
        length="short",
        context=("general", "general_trading", "community"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="exp_03",
        text="لو بتحب تجدد مصادر متابعتك، القناة دي تستحق تلقي عليها نظرة\n{link}",
        category="channel_exploration_invites",
        marketing_angle="refresh_sources",
        tone="friendly",
        length="short",
        context=("general", "gold", "forex", "news"),
    ),
    AdTemplateSpec(
        id="exp_04",
        text="تصفح آخر المنشورات في القناة واحكم بنفسك على جودة المحتوى\n{link}",
        category="channel_exploration_invites",
        marketing_angle="self_evaluation",
        tone="professional",
        length="short",
        context=("general", "technical_analysis", "educational"),
    ),
    AdTemplateSpec(
        id="exp_05",
        text="قناة {destination_name} مناسبة ليك لو بتهتم بمجال {channel_topic}\n{link}",
        category="channel_exploration_invites",
        marketing_angle="topic_fit_explore",
        tone="informative",
        length="short",
        context=("gold", "forex", "crypto", "educational", "technical_analysis"),
        required_variables=("destination_name", "channel_topic"),
    ),
    AdTemplateSpec(
        id="exp_06",
        text="ادخل شوف أسلوب الطرح الأول، ولو عجبك المحتوى خليك متابع\n{link}",
        category="channel_exploration_invites",
        marketing_angle="try_then_follow",
        tone="casual",
        length="short",
        context=("general", "community", "general_trading"),
    ),
    AdTemplateSpec(
        id="exp_07",
        text="مصدر جديد يستحق التجربة لو بتدور على تنوع في القراءات\n{link}",
        category="channel_exploration_invites",
        marketing_angle="diverse_reading",
        tone="informative",
        length="short",
        context=("general", "technical_analysis", "general_trading"),
    ),
    AdTemplateSpec(
        id="exp_08",
        text="لو عندك دقيقة فاضية، بص على القناة دي وشوف طريقتها\n{link}",
        category="channel_exploration_invites",
        marketing_angle="quick_peek",
        tone="casual",
        length="short",
        context=("general", "general_trading"),
    ),
    AdTemplateSpec(
        id="exp_09",
        text="نرحب بكل من يحب يستكشف محتوى مختلف ومنظم عن الأسواق\n{link}",
        category="channel_exploration_invites",
        marketing_angle="open_exploration",
        tone="warm",
        length="short",
        context=("general", "educational", "community"),
    ),

    # ------------------------------------------------------------------
    # 14. Beginner-Friendly Invitations (beginner_friendly_invites) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="beg_01",
        text="لو لسه في البداية وعايز تفهم السوق ببساطة، المكان ده مناسب\n{link}",
        category="beginner_friendly_invites",
        marketing_angle="beginner_welcome",
        tone="warm",
        length="short",
        context=("beginners", "educational", "general"),
    ),
    AdTemplateSpec(
        id="beg_02",
        text="شرح واضح بدون مصطلحات معقدة عشان تبدأ تفهم حركة السوق صح\n{link}",
        category="beginner_friendly_invites",
        marketing_angle="jargon_free",
        tone="friendly",
        length="short",
        context=("beginners", "educational"),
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
        context=("beginners", "educational"),
    ),
    AdTemplateSpec(
        id="beg_06",
        text="أهم المفاهيم الأساسية اللي محتاجها في بدايتك متجمعة ومشروحة هنا\n{link}",
        category="beginner_friendly_invites",
        marketing_angle="essentials_guide",
        tone="informative",
        length="short",
        context=("beginners", "educational"),
    ),
    AdTemplateSpec(
        id="beg_07",
        text="مكان مريح للمبتدئين يقرأوا فيه أساسيات إدارة المخاطر وفهم الأسواق\n{link}",
        category="beginner_friendly_invites",
        marketing_angle="safe_learning_space",
        tone="warm",
        length="short",
        context=("beginners", "educational", "community"),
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
        text="اسأل واتعلم الأساسيات بهدوء من شروحات قصيرة ومباشرة للمبتدئين هنا\n{link}",
        category="beginner_friendly_invites",
        marketing_angle="interactive_basics",
        tone="friendly",
        length="short",
        context=("beginners", "community", "educational"),
    ),

    # ------------------------------------------------------------------
    # 15. Friendly Casual Recommendations (friendly_casual_recs) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="cas_01",
        text="لو بتتابع السوق بشكل عام، القناة دي ممكن تهمك جداً\n{link}",
        category="friendly_casual_recs",
        marketing_angle="casual_pointer",
        tone="casual",
        length="ultra_short",
        context=("general", "general_trading", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="cas_02",
        text="قعدة هادية على الشارت وكلام مفهوم، بص على القناة دي\n{link}",
        category="friendly_casual_recs",
        marketing_angle="relaxed_vibe",
        tone="casual",
        length="short",
        context=("technical_analysis", "general_trading", "community"),
    ),
    AdTemplateSpec(
        id="cas_03",
        text="لو معاك دقيقة، طلة سريعة على القناة دي هتعجبك غالباً\n{link}",
        category="friendly_casual_recs",
        marketing_angle="friendly_nudge",
        tone="casual",
        length="short",
        context=("general", "community", "general_trading"),
    ),
    AdTemplateSpec(
        id="cas_04",
        text="للي بيحبوا القنوات الرايقة في {channel_topic}، جربوا تتابعوا هنا\n{link}",
        category="friendly_casual_recs",
        marketing_angle="chill_niche",
        tone="casual",
        length="short",
        context=("gold", "forex", "crypto", "general_trading"),
        required_variables=("channel_topic",),
    ),
    AdTemplateSpec(
        id="cas_05",
        text="حبيت أسيبلكم الرابط ده هنا يمكن يطلع مناسب لاهتماماتكم اليومية\n{link}",
        category="friendly_casual_recs",
        marketing_angle="light_drop",
        tone="warm",
        length="short",
        context=("general", "community"),
    ),
    AdTemplateSpec(
        id="cas_06",
        text="قناة دمها خفيف ومحتواها عملي ومنظم، خليك قريب منها هنا\n{link}",
        category="friendly_casual_recs",
        marketing_angle="approachable_channel",
        tone="friendly",
        length="short",
        context=("general", "community", "general_trading"),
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
        text="شوف القناة دي وقت فراغك، محتواها خفيف ومفيد للمتابعين\n{link}",
        category="friendly_casual_recs",
        marketing_angle="leisure_check",
        tone="friendly",
        length="short",
        context=("general", "educational", "community"),
    ),
    AdTemplateSpec(
        id="cas_09",
        text="أغلب متابعين {channel_name} بيحبوا النوع ده من المحتوى الهادي\n{link}",
        category="friendly_casual_recs",
        marketing_angle="audience_affinity",
        tone="warm",
        length="short",
        context=("general", "gold", "forex", "general_trading"),
        required_variables=("channel_name",),
    ),

    # ------------------------------------------------------------------
    # 16. Direct & Extremely Short Invitations (direct_short_invites) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="dir_01",
        text="محتوى متخصص للمهتمين بالتداول والتحليل وتقدر تتابعه من هنا\n{link}",
        category="direct_short_invites",
        marketing_angle="direct_value",
        tone="direct",
        length="ultra_short",
        context=("general_trading", "technical_analysis", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="dir_02",
        text="كل تحديثات {destination_name} اليومية هتلاقيها متجمعة في الرابط ده\n{link}",
        category="direct_short_invites",
        marketing_angle="direct_channel_link",
        tone="direct",
        length="ultra_short",
        context=("general", "general_trading", "gold", "forex"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="dir_03",
        text="لو مهتم بمتابعة الفوركس والأسواق بشكل عملي، شوف هنا\n{link}",
        category="direct_short_invites",
        marketing_angle="direct_niche",
        tone="direct",
        length="ultra_short",
        context=("forex", "general_trading"),
    ),
    AdTemplateSpec(
        id="dir_04",
        text="رابط مباشر لقناة متخصصة في قراءة الأسواق ومتابعة الأخبار\n{link}",
        category="direct_short_invites",
        marketing_angle="straight_link",
        tone="direct",
        length="ultra_short",
        context=("news", "general_trading", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="dir_05",
        text="تابع التحليلات اليومية والملخصات المختصرة عبر قناة {destination_name}\n{link}",
        category="direct_short_invites",
        marketing_angle="direct_follow",
        tone="direct",
        length="ultra_short",
        context=("technical_analysis", "general_trading", "gold", "forex"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="dir_06",
        text="للمهتمين بمتابعة الذهب وحركة الأسعار اليومية، تفضل من هنا\n{link}",
        category="direct_short_invites",
        marketing_angle="direct_gold",
        tone="direct",
        length="ultra_short",
        context=("gold", "forex"),
    ),
    AdTemplateSpec(
        id="dir_07",
        text="دخول مباشر لمتابعة محتوى القناة والاطلاع على آخر المنشورات\n{link}",
        category="direct_short_invites",
        marketing_angle="direct_access",
        tone="direct",
        length="ultra_short",
        context=("general", "general_trading"),
    ),
    AdTemplateSpec(
        id="dir_08",
        text="مصدر مباشر ومرتب لمتابعة السوق بدون إطالة أو تشتيت\n{link}",
        category="direct_short_invites",
        marketing_angle="clean_source",
        tone="direct",
        length="ultra_short",
        context=("general", "general_trading", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="dir_09",
        text="انضمام سريع لمتابعة مستجدات {channel_topic} على مدار اليوم هنا\n{link}",
        category="direct_short_invites",
        marketing_angle="direct_topic",
        tone="direct",
        length="ultra_short",
        context=("gold", "forex", "crypto", "news", "technical_analysis"),
        required_variables=("channel_topic",),
    ),

    # ------------------------------------------------------------------
    # 17. Professional & Trustworthy Announcements (professional_trustworthy) - 9 templates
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
        text="قناة {destination_name} تركز على الشفافية وعرض الفكرة التحليلية كاملة\n{link}",
        category="professional_trustworthy",
        marketing_angle="transparent_analysis",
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
        text="للباحثين عن طرح رصين ومهني في متابعة الأسواق المالية هنا\n{link}",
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
        text="معايير واضحة في اختيار الفرص ومتابعتها بواقعية كاملة هنا\n{link}",
        category="professional_trustworthy",
        marketing_angle="realistic_criteria",
        tone="professional",
        length="short",
        context=("general_trading", "technical_analysis"),
    ),
    AdTemplateSpec(
        id="pro_08",
        text="تغطية مهنية لحركة الأسواق تعتمد على المعطيات والشارت فقط\n{link}",
        category="professional_trustworthy",
        marketing_angle="data_driven",
        tone="analytical",
        length="short",
        context=("technical_analysis", "news", "forex", "gold"),
    ),
    AdTemplateSpec(
        id="pro_09",
        text="لجمهور {channel_name}، نشارككم قناة تهتم بالجودة والوضوح المهني\n{link}",
        category="professional_trustworthy",
        marketing_angle="professional_share",
        tone="professional",
        length="short",
        context=("general_trading", "technical_analysis", "general"),
        required_variables=("channel_name",),
    ),

    # ------------------------------------------------------------------
    # 18. Special Occasions & Genuine Milestones (special_occasions_milestones) - 9 templates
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
        text="اليوم نشارككم خطوة جديدة وتطويراً حقيقياً في محتوى {destination_name}\n{link}",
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
        text="احتفالاً بـ {milestone}، يسعدنا وجودكم معنا في المتابعة اليومية هنا\n{link}",
        category="special_occasions_milestones",
        marketing_angle="verified_milestone",
        tone="warm",
        length="short",
        context=("community", "general"),
        required_variables=("milestone",),
        urgency_type="verified_milestone",
    ),
    AdTemplateSpec(
        id="mil_06",
        text="سعداء بتوسع مجتمع {destination_name} ونرحب بكل مهتم جديد معنا\n{link}",
        category="special_occasions_milestones",
        marketing_angle="community_growth",
        tone="warm",
        length="short",
        context=("community", "general"),
        required_variables=("destination_name",),
        urgency_type="verified_milestone",
    ),
    AdTemplateSpec(
        id="mil_07",
        text="مع بداية مرحلة جديدة في المحتوى، تقدر تتابع التحديثات من هنا\n{link}",
        category="special_occasions_milestones",
        marketing_angle="new_chapter",
        tone="friendly",
        length="short",
        context=("general", "general_trading"),
    ),
    AdTemplateSpec(
        id="mil_08",
        text="مناسبة خاصة لتوجيه الشكر لمتابعي {channel_name} ومشاركة هذا المصدر\n{link}",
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
        text="بمناسبة {event}، نشارككم تغطية وملاحظات يومية محدثة في القناة\n{link}",
        category="special_occasions_milestones",
        marketing_angle="verified_occasion",
        tone="informative",
        length="short",
        context=("news", "general"),
        required_variables=("event",),
        urgency_type="verified_event",
    ),

    # ------------------------------------------------------------------
    # 19. Questions That Naturally Encourage Curiosity (curiosity_questions) - 9 templates
    # ------------------------------------------------------------------
    AdTemplateSpec(
        id="q_01",
        text="بتتابع تحركات الذهب الفترة دي؟ ممكن يهمك اللي بينزل هنا\n{link}",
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
        context=("general", "educational", "beginners", "general_trading"),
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
        text="عايز مصدر واحد يلخصلك أهم حركة العملات والأخبار يومياً؟\n{link}",
        category="curiosity_questions",
        marketing_angle="convenience_question",
        tone="curious",
        length="short",
        context=("forex", "news", "general_trading"),
    ),
    AdTemplateSpec(
        id="q_05",
        text="إيه رأيك تشوف قراءة الشارت في {destination_name} وتحكم بنفسك؟\n{link}",
        category="curiosity_questions",
        marketing_angle="invite_opinion",
        tone="friendly",
        length="short",
        context=("technical_analysis", "general_trading", "general"),
        required_variables=("destination_name",),
    ),
    AdTemplateSpec(
        id="q_06",
        text="محتاج تفهم حركة {channel_topic} أوضح من غير تعقيد؟ تفضل هنا\n{link}",
        category="curiosity_questions",
        marketing_angle="topic_clarity_question",
        tone="curious",
        length="short",
        context=("gold", "forex", "crypto", "technical_analysis", "educational"),
        required_variables=("channel_topic",),
    ),
    AdTemplateSpec(
        id="q_07",
        text="لسه بتتوه وسط أخبار السوق الكتير ومش لاقي ملخص مرتب؟\n{link}",
        category="curiosity_questions",
        marketing_angle="pain_point_question",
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
        text="مهتم تضيف قناة منظمة ومفيدة لقائمة متابعاتك اليومية على تليجرام؟\n{link}",
        category="curiosity_questions",
        marketing_angle="list_addition_question",
        tone="friendly",
        length="short",
        context=("general", "community", "general_trading"),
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
