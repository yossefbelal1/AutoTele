# -*- coding: utf-8 -*-
"""
Compatibility wrapper delegating legacy permutation_ad_engine callers
to the upgraded human-like, credible, 8-15 word Ad Template Library & Engine.
"""

from __future__ import annotations

import random
from typing import Optional

from ad_template_library import AD_TEMPLATE_LIBRARY, AdTemplateSpec
from ad_selection_engine import render_ad_template


class ModularPermutationEngine:
    """
    Backward-compatible facade backed by the credible 171+ template library.
    Replaces legacy fabricated scarcity/long multi-paragraph generators.
    """

    def __init__(self):
        self.safe_specs = [
            s for s in AD_TEMPLATE_LIBRARY
            if s.urgency_type == "none" and not s.required_variables
        ]
        self.total_permutations = len(AD_TEMPLATE_LIBRARY)

    def generate_raw_template(self, seed: Optional[int] = None) -> str:
        rng = random.Random(seed) if seed is not None else random
        spec: AdTemplateSpec = rng.choice(self.safe_specs)
        return spec.text

    def generate_ad(
        self,
        title: str,
        link: str,
        extra_link: Optional[str] = None,
        members_count: Optional[int] = None,
        seed: Optional[int] = None,
    ) -> str:
        raw_tmpl = self.generate_raw_template(seed=seed)
        return render_ad_template(
            template=raw_tmpl,
            title=title,
            link=link,
            extra_link=extra_link,
            members_count=members_count,
            is_user_template=False,
            enforce_limits=True,
        )


permutation_engine = ModularPermutationEngine()
