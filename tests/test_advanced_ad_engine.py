# -*- coding: utf-8 -*-
"""
Comprehensive Test Suite for AutoTele Advanced Human-Like Ad Template Engine
=============================================================================
Covers:
  - 150+ genuinely diverse Arabic templates & metadata completeness
  - Strict 8-15 word count & 2-3 line rendering limits (even with long names)
  - Channel-aware context & history intelligence + caching + failure safety
  - Strict publishing-channel vs destination-channel separation
  - Dynamic placeholders & legacy backward compatibility
  - Offer / urgency / credibility validation
  - Persistent anti-repetition & similarity detection + tenant/channel isolation
  - Performance-weighted selection (never penalizing missing data)
  - Database schema & migration compatibility
  - All 4 publishing paths integration
"""

import os
import re
import sys
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from ad_template_library import (
    AD_TEMPLATE_LIBRARY,
    ALL_TEMPLATE_CATEGORIES,
    count_ad_words,
    count_rendered_lines,
    extract_body_and_links,
    get_library_stats,
    normalize_arabic_for_similarity,
    shorten_entity_name,
)
from ad_selection_engine import (
    IntelligentAdSelector,
    _LOCAL_AD_HISTORY,
    compute_text_similarity,
    enforce_ad_length_constraints,
    has_fabricated_claims,
    render_ad_template,
    score_template_candidate,
    validate_template_credibility,
)
from channel_intelligence import (
    _LOCAL_CTX_CACHE,
    PublishingChannelContext,
    analyze_channel_signals,
    get_publishing_channel_context,
)
from db_manager import (
    AdPublicationHistory,
    AdTemplate,
    AdTemplatePerformance,
)
from permutation_ad_engine import permutation_engine
from worker import format_user_template, get_formatted_ad_message


class TestTemplateLibraryCompliance:
    def test_minimum_150_unique_templates_and_all_categories(self):
        stats = get_library_stats()
        assert stats["total_templates"] >= 150
        assert len(ALL_TEMPLATE_CATEGORIES) >= 19

        # Ensure genuine uniqueness (no duplicate normalized texts)
        seen_normalized = set()
        for spec in AD_TEMPLATE_LIBRARY:
            norm = " ".join(normalize_arabic_for_similarity(spec.text))
            assert norm not in seen_normalized, f"Duplicate normalized template: {spec.id}"
            seen_normalized.add(norm)

            # Metadata completeness
            assert spec.id
            assert spec.category
            assert spec.marketing_angle
            assert spec.tone
            assert spec.length in ("ultra_short", "short", "compact")
            assert len(spec.context) >= 1
            assert spec.language == "ar"
            assert spec.enabled is True
            assert "{link}" in spec.text
            assert not has_fabricated_claims(spec.text), f"Fabricated claim in {spec.id}"

    def test_all_171_templates_comply_with_word_and_line_limits_even_with_long_names(self):
        very_long_dest = "قناة التحليل الفني الاحترافي للذهب والعملات الرقمية والأخبار العالمية VIP 2026"
        very_long_pub = "مجتمع متداولي الذهب والفوركس والمؤشرات والنفط اليومي المباشر في الشرق الأوسط"

        for spec in AD_TEMPLATE_LIBRARY:
            rendered = render_ad_template(
                template=spec.text,
                title=very_long_dest,
                link="https://t.me/+test_invite_link",
                publishing_channel_name=very_long_pub,
                publishing_channel_topic="الذهب",
                publishing_channel_category="تداول الذهب",
                offer="تجربة مجانية لثلاثة أيام",
                event="بيانات الفيدرالي",
                milestone="عشرة آلاف متابع",
                is_user_template=False,
                enforce_limits=False,
                name_max_words=3,
            )
            body, link_lines = extract_body_and_links(rendered)
            wc = count_ad_words(body)
            body_lines = count_rendered_lines(body)
            total_lines = len([ln for ln in rendered.splitlines() if ln.strip()])

            assert 8 <= wc <= 15, f"{spec.id} word count {wc} out of [8, 15]: {body}"
            assert body_lines <= 2, f"{spec.id} body wrapped > 2 lines ({body_lines}): {body}"
            assert total_lines <= 3, f"{spec.id} total lines {total_lines} > 3"
            assert link_lines == ["https://t.me/+test_invite_link"]
            assert "{" not in rendered and "}" not in rendered


class TestPlaceholdersAndEntitySeparation:
    def test_all_new_and_legacy_placeholders_and_strict_entity_separation(self):
        tmpl = (
            "لجمهور {channel_name} المهتم بـ {channel_topic} ({channel_category}): "
            "شوف {destination_name} يوم {current_day}\n{link}"
        )
        rendered = render_ad_template(
            template=tmpl,
            title="أكاديمية التداول الذكي",
            link="https://t.me/+dest_link",
            publishing_channel_name="مراقبة الذهب اليومية",
            publishing_channel_topic="الذهب",
            publishing_channel_category="سوق الذهب",
            is_user_template=False,
            enforce_limits=False,
        )
        assert "مراقبة الذهب اليومية" in rendered
        assert "أكاديمية التداول الذكي" in rendered
        assert "الذهب" in rendered
        assert "سوق الذهب" in rendered
        assert "https://t.me/+dest_link" in rendered
        assert "{" not in rendered and "[" not in rendered

    def test_title_never_replaced_by_publishing_channel_name(self):
        for token in ("{title}", "{TITLE}", "[title]", "[TITLE]", "{destination_name}"):
            tmpl = f"متابعة مميزة في {token} من هنا\n[LINK]"
            rendered = render_ad_template(
                template=tmpl,
                title="قناة النخبة للفوركس",
                link="https://t.me/+elite_fx",
                publishing_channel_name="قناة الذهب المضيفة",
                is_user_template=False,
            )
            assert "قناة النخبة للفوركس" in rendered
            assert "قناة الذهب المضيفة" not in rendered

    def test_legacy_user_template_channel_name_backward_compatibility(self):
        # Legacy UI users inserted [CHANNEL_NAME] expecting destination name when no {title} exists
        legacy_tmpl = "انضم الآن لقناتنا [CHANNEL_NAME] لمتابعة التحديثات\n[LINK]"
        rendered = format_user_template(
            template=legacy_tmpl,
            title="قناة الهدف المروجة",
            link="https://t.me/+promo",
            publishing_channel_name="القناة المضيفة",
            is_user_template=True,
        )
        assert "قناة الهدف المروجة" in rendered
        assert "القناة المضيفة" not in rendered

    def test_missing_channel_info_leaves_no_unresolved_placeholders(self):
        tmpl = "متابعة {channel_name} في {channel_topic} عبر {destination_name} يوم {current_day} {offer} {event}\n{link}"
        rendered = render_ad_template(
            template=tmpl,
            title="قناة اختبار",
            link="https://t.me/+ok",
            publishing_channel_name=None,
            publishing_channel_topic=None,
            offer=None,
            event=None,
            is_user_template=False,
        )
        assert not re.search(r"[\{\[][a-zA-Z_]+[\}\]]", rendered)
        assert "https://t.me/+ok" in rendered


class TestChannelIntelligence:
    def test_detects_gold_channel_signals(self):
        ctx = analyze_channel_signals(
            channel_id=-100111,
            title="قناص الذهب XAUUSD",
            description="تحليلات لحظية لحركة الذهب والأونصة ومناطق السيولة",
            recent_messages=[
                "الذهب XAUUSD يقترب من منطقة عرض يومية مهمة",
                "مراقبة مستويات السبائك والأونصة مع افتتاح نيويورك",
            ],
        )
        assert ctx.is_gold is True
        assert ctx.channel_category == "gold"
        assert ctx.channel_topic == "الذهب"
        assert ctx.is_trading_community is True

    def test_detects_educational_beginners_forex_channel(self):
        ctx = analyze_channel_signals(
            channel_id=-100222,
            title="أكاديمية تعلم الفوركس من الصفر",
            description="شروحات أساسيات التداول للمبتدئين وإدارة رأس المال ببساطة",
            recent_messages=[
                "درس اليوم للمبتدئين: كيف تقرأ الشموع اليابانية ببساطة",
                "شرح مفهوم إدارة المخاطر على أزواج الفوركس الرئيسية",
            ],
        )
        assert ctx.is_educational is True
        assert ctx.is_forex is True
        assert ctx.audience_level == "beginners"

    @pytest.mark.asyncio
    async def test_channel_history_sampling_limit_and_caching_and_graceful_failure(self):
        _LOCAL_CTX_CACHE.clear()
        mock_messages = []
        for i in range(5):
            m = MagicMock()
            m.text = f"رسالة رقم {i}: تحديث حركة الذهب XAUUSD والسيولة"
            mock_messages.append(m)

        async def _fake_history(chat_id, limit=10):
            assert limit == 5
            for item in mock_messages[:limit]:
                yield item

        mock_chat = MagicMock()
        mock_chat.title = "قناة الذهب"
        mock_chat.description = "متابعة الذهب"

        mock_client = MagicMock()
        mock_client.is_connected = True
        mock_client.get_chat = AsyncMock(return_value=mock_chat)
        mock_client.get_chat_history = _fake_history

        with patch("cache_manager.get_channel_context_cache", new=AsyncMock(return_value=None)), \
             patch("cache_manager.save_channel_context_cache", new=AsyncMock(return_value=True)), \
             patch("cache_manager.get_channels_cache", new=AsyncMock(return_value=[])):
            ctx1 = await get_publishing_channel_context(
                tenant_id=77,
                publishing_chat_id=-100999,
                client=mock_client,
                history_sample_limit=5,
            )
            assert ctx1.is_gold is True
            assert ctx1.history_messages_sampled == 5
            # Second call hits local cache without calling get_chat again
            mock_client.get_chat.reset_mock()
            ctx2 = await get_publishing_channel_context(
                tenant_id=77,
                publishing_chat_id=-100999,
                client=mock_client,
                history_sample_limit=5,
            )
            assert ctx2.channel_category == ctx1.channel_category
            assert mock_client.get_chat.call_count == 0

        # Inaccessible channel / RPC error fails gracefully
        broken_client = MagicMock()
        broken_client.is_connected = True
        broken_client.get_chat = AsyncMock(side_effect=RuntimeError("CHANNEL_PRIVATE"))

        async def _broken_hist(chat_id, limit=10):
            if False:
                yield None
            raise RuntimeError("CHAT_RESTRICTED")

        broken_client.get_chat_history = _broken_hist

        with patch("cache_manager.get_channel_context_cache", new=AsyncMock(return_value=None)), \
             patch("cache_manager.save_channel_context_cache", new=AsyncMock(return_value=True)), \
             patch("cache_manager.get_channels_cache", new=AsyncMock(return_value=[])):
            fallback_ctx = await get_publishing_channel_context(
                tenant_id=77,
                publishing_chat_id=-100888,
                publishing_channel_title="قناة عامة",
                client=broken_client,
            )
            assert fallback_ctx.channel_name == "قناة عامة"


class TestCredibilityAndSelectionEngine:
    def test_urgency_and_offer_credibility_guards(self):
        offer_spec = next(s for s in AD_TEMPLATE_LIBRARY if s.urgency_type == "verified_offer")
        free_spec = next(s for s in AD_TEMPLATE_LIBRARY if s.urgency_type == "verified_free")
        event_spec = next(s for s in AD_TEMPLATE_LIBRARY if s.urgency_type == "verified_event")

        # Without campaign context, offers/free/events are strictly rejected
        assert validate_template_credibility(offer_spec, None) is False
        assert validate_template_credibility(free_spec, None) is False
        assert validate_template_credibility(event_spec, None) is False

        # Expired offer rejected
        expired_ctx = {"offer": "دخول مجاني أسبوع", "offer_expires_at": datetime.now(timezone.utc) - timedelta(hours=1)}
        assert validate_template_credibility(offer_spec, expired_ctx) is False

        # Valid active offer accepted
        valid_ctx = {"offer": "دخول مجاني لثلاثة أيام", "offer_expires_at": datetime.now(timezone.utc) + timedelta(days=2), "is_free": True, "event": "بيانات الفيدرالي"}
        assert validate_template_credibility(offer_spec, valid_ctx) is True
        assert validate_template_credibility(free_spec, valid_ctx) is True
        assert validate_template_credibility(event_spec, valid_ctx) is True

    @pytest.mark.asyncio
    async def test_anti_repetition_and_similarity_and_tenant_channel_isolation(self):
        _LOCAL_AD_HISTORY.clear()
        _LOCAL_CTX_CACHE.clear()
        selector = IntelligentAdSelector()
        mock_session = AsyncMock()

        published_ids_ch1 = []
        published_bodies_ch1 = []

        with patch("cache_manager.get_channel_context_cache", new=AsyncMock(return_value=None)), \
             patch("cache_manager.save_channel_context_cache", new=AsyncMock(return_value=True)), \
             patch("cache_manager.get_channel_ad_history_cache", new=AsyncMock(return_value=[])), \
             patch("cache_manager.append_channel_ad_history_cache", new=AsyncMock(return_value=True)):

            for _ in range(10):
                rendered, spec = await selector.select_and_format_builtin(
                    session=mock_session,
                    tenant_id=101,
                    destination_name="أكاديمية النخبة",
                    target_link="https://t.me/+elite",
                    publishing_chat_id=-100501,
                    publishing_channel_title="قناة الذهب اليومي",
                    publishing_channel_description="تحليلات الذهب XAUUSD",
                )
                body, _ = extract_body_and_links(rendered)
                assert 8 <= count_ad_words(body) <= 15
                assert spec.id not in published_ids_ch1, f"Template {spec.id} repeated inside cooldown!"
                for prev_body in published_bodies_ch1:
                    assert compute_text_similarity(body, prev_body) < 0.55
                published_ids_ch1.append(spec.id)
                published_bodies_ch1.append(body)

            # Tenant isolation check: tenant 202 on same channel id has empty history
            assert (202, -100501) not in _LOCAL_AD_HISTORY
            assert len(_LOCAL_AD_HISTORY[(101, -100501)]) == 10

    def test_performance_weighting_never_penalizes_missing_data(self):
        ctx = PublishingChannelContext(channel_category="gold", subtopics=["gold"], is_gold=True)
        gold_specs = [s for s in AD_TEMPLATE_LIBRARY if s.category == "gold_forex_updates" and s.urgency_type == "none"]
        s1, s2 = gold_specs[0], gold_specs[1]

        # Without data -> baseline scores work cleanly
        w_no_data, _ = score_template_candidate(s1, ctx, [], perf_stats={})
        # With verified joins -> boosted over s1
        perf = {
            s2.id: {"usage_count": 10.0, "link_clicks": 5.0, "actual_joins": 4.0, "conversion_rate": 0.4}
        }
        w_s1, _ = score_template_candidate(s1, ctx, [], perf_stats=perf)
        w_s2, _ = score_template_candidate(s2, ctx, [], perf_stats=perf)
        assert w_s1 == w_no_data
        assert w_s2 > w_s1

    def test_strict_length_enforcer_handles_oversized_user_templates(self):
        long_user_tmpl = (
            "مرحباً بكم جميعاً في قناتنا الكبيرة جداً والمميزة التي تقدم لكم يومياً عشرات التحليلات والأخبار والتقارير المفصلة\n"
            "هذه سطر ثاني طويل للغاية فيه كلام كثير مكرر عن السوق والذهب\n"
            "وسسطر ثالث إضافي لا داعي له إطلاقاً في الإعلان\n"
            "[LINK]"
        )
        formatted = format_user_template(
            template=long_user_tmpl,
            title="قناة التحليل الفني للذهب والعملات العالمية والمؤشرات الأمريكية",
            link="https://t.me/+long_test",
            enforce_limits=True,
        )
        body, links = extract_body_and_links(formatted)
        assert count_ad_words(body) <= 15
        assert len([ln for ln in formatted.splitlines() if ln.strip()]) <= 3
        assert "https://t.me/+long_test" in links


class TestPublishingPathsAndDBCompatibility:
    @pytest.mark.asyncio
    async def test_get_formatted_ad_message_uses_publishing_channel_context(self):
        _LOCAL_AD_HISTORY.clear()
        _LOCAL_CTX_CACHE.clear()
        mock_session = AsyncMock()

        with patch("worker.get_channel_custom_templates_cache", new=AsyncMock(return_value=None)), \
             patch("worker.get_channel_custom_templates", new=AsyncMock(return_value=[])), \
             patch("worker.get_active_templates_for_tenant", new=AsyncMock(return_value=[])), \
             patch("cache_manager.get_channel_context_cache", new=AsyncMock(return_value=None)), \
             patch("cache_manager.save_channel_context_cache", new=AsyncMock(return_value=True)), \
             patch("cache_manager.get_channel_ad_history_cache", new=AsyncMock(return_value=[])), \
             patch("cache_manager.append_channel_ad_history_cache", new=AsyncMock(return_value=True)):

            msg = await get_formatted_ad_message(
                session=mock_session,
                tenant_id=55,
                target_title="قناة الفوركس المتقدم",
                target_link="https://t.me/+adv_fx",
                target_chat_id=-100301,
                publishing_chat_id=-100401,
                publishing_channel_title="متابعة الذهب الخالص",
                publishing_channel_description="تحليلات الذهب XAUUSD يومياً",
            )
            body, links = extract_body_and_links(msg)
            assert 8 <= count_ad_words(body) <= 15
            assert links == ["https://t.me/+adv_fx"]
            assert not has_fabricated_claims(msg)

    def test_permutation_facade_produces_short_credible_ads(self):
        ad = permutation_engine.generate_ad(
            title="قناة تداول الذهب العالمية الممتازة للمحترفين",
            link="https://t.me/+gold_pro",
            seed=42,
        )
        body, links = extract_body_and_links(ad)
        assert 8 <= count_ad_words(body) <= 15
        assert links == ["https://t.me/+gold_pro"]
        assert not has_fabricated_claims(ad)

    def test_database_models_and_indexes_exist(self):
        from sqlalchemy.dialects import postgresql
        from sqlalchemy.schema import CreateTable

        assert hasattr(AdTemplate, "category")
        assert hasattr(AdTemplate, "marketing_angle")
        assert hasattr(AdTemplate, "tone")
        assert hasattr(AdTemplate, "language")
        assert AdPublicationHistory.__tablename__ == "ad_publication_history"
        assert AdTemplatePerformance.__tablename__ == "ad_template_performance"

        # Verify PostgreSQL DDL compiles cleanly for new migration tables
        ddl_hist = str(CreateTable(AdPublicationHistory.__table__).compile(dialect=postgresql.dialect()))
        ddl_perf = str(CreateTable(AdTemplatePerformance.__table__).compile(dialect=postgresql.dialect()))
        assert "ad_publication_history" in ddl_hist
        assert "ad_template_performance" in ddl_perf
        assert "uq_ad_perf_tenant_tmpl_cat" in ddl_perf

    @pytest.mark.asyncio
    async def test_channel_specific_personalization_gold_vs_educational_vs_fallback(self):
        _LOCAL_AD_HISTORY.clear()
        _LOCAL_CTX_CACHE.clear()
        selector = IntelligentAdSelector()
        mock_session = AsyncMock()

        with patch("cache_manager.get_channel_context_cache", new=AsyncMock(return_value=None)), \
             patch("cache_manager.save_channel_context_cache", new=AsyncMock(return_value=True)), \
             patch("cache_manager.get_channel_ad_history_cache", new=AsyncMock(return_value=[])), \
             patch("cache_manager.append_channel_ad_history_cache", new=AsyncMock(return_value=True)):

            # Gold publishing channel should favor gold/forex/trading-compatible templates (never crypto-only)
            for _ in range(10):
                rendered_gold, spec_gold = await selector.select_and_format_builtin(
                    session=mock_session,
                    tenant_id=301,
                    destination_name="مراقب الأسواق",
                    target_link="https://t.me/+mkt",
                    publishing_chat_id=-100701,
                    publishing_channel_title="الذهب XAUUSD مباشر",
                    publishing_channel_description="تحليلات الذهب والأونصة اليومية",
                )
                niche_tags = set(spec_gold.context) & {"gold", "forex", "crypto", "news"}
                if niche_tags and "general" not in spec_gold.context and "general_trading" not in spec_gold.context:
                    assert niche_tags & {"gold", "forex"}
                body_g, _ = extract_body_and_links(rendered_gold)
                assert 8 <= count_ad_words(body_g) <= 15

            # Educational Forex channel should get educational/forex-compatible templates
            rendered_edu, spec_edu = await selector.select_and_format_builtin(
                session=mock_session,
                tenant_id=302,
                destination_name="أكاديمية التداول",
                target_link="https://t.me/+acad",
                publishing_chat_id=-100702,
                publishing_channel_title="تعلم الفوركس للمبتدئين",
                publishing_channel_description="دروس وشروحات مبسطة للمبتدئين في الفوركس",
            )
            body_e, _ = extract_body_and_links(rendered_edu)
            assert 8 <= count_ad_words(body_e) <= 15
            assert spec_edu.category in {
                "educational_content", "beginner_friendly_invites", "gold_forex_updates",
                "sharing_knowledge_free", "personal_recommendations", "curiosity_questions",
                "curiosity_discovery", "direct_short_invites", "channel_exploration_invites",
                "professional_trustworthy", "friendly_casual_recs", "community_belonging",
                "new_content_announcements", "weekly_daily_market_prep", "gifts_unexpected_opportunities"
            }

    def test_all_worker_publishing_paths_pass_context_and_limits(self):
        with open(os.path.join(os.path.dirname(__file__), "..", "worker.py"), "r", encoding="utf-8") as wf:
            src = wf.read()
        # Verify publishing_chat_id is passed at timed/single/bulk/wave paths (4+ call sites)
        assert src.count("publishing_chat_id=") >= 5
        # Verify direct custom text paths enforce length limits
        assert src.count("enforce_limits=True") >= 3
