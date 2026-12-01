from datetime import datetime
from typing import List
from src.scoring.base import BaseScorer, logger
from src.models import RawSignal, Opportunity


class MockScorer(BaseScorer):
    """
    Deterministic offline rule-based scoring engine.
    Used for safe dry runs, mock pipeline verification, and emergency fallback.
    """
    def __init__(self):
        super().__init__(name="Deterministic-Mock-Scorer")

    def evaluate(self, signals: List[RawSignal]) -> List[Opportunity]:
        logger.info(f"Using MockScorer to evaluate {len(signals)} signals...")
        today_str = datetime.utcnow().strftime("%Y-%m-%d")
        opportunities: List[Opportunity] = []

        for sig in signals:
            title_lower = sig.title.lower()
            body_lower = sig.body.lower()

            # Intelligent heuristic determination
            if "mushroom" in title_lower or "supplement" in body_lower or "focus" in title_lower:
                vertical = "Health & Wellness / Functional Supplements"
                demand = 9
                saturation = 4
                why_unsat = "Incumbents rely on generic gym branding; massive vacuum for remote desk worker 'afternoon brain fog' angles."
                angle = "3-second pattern interrupt UGC: Split screen showing 3PM coffee crash vs. 3PM clean focus."
            elif "mouth tape" in title_lower or "sleep" in body_lower or "oura" in body_lower:
                vertical = "Sleep Optimization / Biohacking DTC"
                demand = 8
                saturation = 3
                why_unsat = "Surging Oura/Whoop sleep tracker awareness without premium DTC mouth-tape brands owning Facebook feed."
                angle = "Educational 'Why mouth breathing ruins deep sleep' carousel + 30-day money-back bundle offer."
            elif "red light" in title_lower or "hair" in title_lower or "scalp" in body_lower:
                vertical = "Beauty & Hair Care / Tech Hardware"
                demand = 8
                saturation = 3
                why_unsat = "Market split between $400 clinical helmets and $15 broken pens. Mid-tier $79 scalp wand is wide open."
                angle = "Trichologist microscope before/after hook demonstrating red light cellular scalp stimulation."
            elif "comfyui" in title_lower or "video ad" in title_lower or "ugc" in body_lower:
                vertical = "AI Creative Tech / Marketing Automation"
                demand = 9
                saturation = 2
                why_unsat = "Most media buyers are non-technical and struggle with Python/ComfyUI workflows. Packaged turnkey wrappers win."
                angle = "Self-serve web UI that turns Shopify product links into 5 automated 9:16 vertical TikTok/Reels UGC ads."
            elif "adcreative" in title_lower or "hacker news" in sig.source.lower():
                vertical = "SaaS / B2B Marketing Tech"
                demand = 7
                saturation = 4
                why_unsat = "Agencies are hemorrhaging margin on manual creative production; high willingness to pay for predictive hook scoring."
                angle = "Free audit tool that scans brand's live Meta Ad Library and ranks creative retention decay."
            else:
                # Generic fallback heuristic
                vertical = "E-commerce & Direct Response" if sig.track == "Facebook Ads" else "AI & Software Tools"
                demand = 7
                saturation = 4
                why_unsat = "Underserved micro-demographic with low creative differentiation among existing sellers."
                angle = "High-converting UGC video hook highlighting immediate before/after transformation."

            net_score = Opportunity.calculate_net_score(demand, saturation)

            opportunities.append(
                Opportunity(
                    date_found=today_str,
                    track=sig.track,
                    title=sig.title.replace("Trending Search: ", "").replace("Meta Ad Library Niche Check: ", "").strip("'\""),
                    target_vertical=vertical,
                    demand_score=demand,
                    saturation_score=saturation,
                    net_opportunity_score=net_score,
                    why_unsaturated=why_unsat,
                    actionable_angle=angle,
                    source_url=sig.url,
                    alert_sent="No",
                    status="New"
                )
            )

        return opportunities
