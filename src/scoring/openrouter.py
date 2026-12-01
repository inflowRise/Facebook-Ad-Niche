import json
import re
import requests
from datetime import datetime
from typing import List, Dict
from src.scoring.base import BaseScorer, logger
from src.scoring.prompts import SYSTEM_PROMPT, build_evaluation_prompt
from src.models import RawSignal, Opportunity


class OpenRouterScorer(BaseScorer):
    API_URL = "https://openrouter.ai/api/v1/chat/completions"

    def __init__(self, api_key: str, model: str = "meta-llama/llama-3.3-70b-instruct:free"):
        super().__init__(name="OpenRouter-Fallback")
        self.api_key = api_key
        self.model = model

    def evaluate(self, signals: List[RawSignal]) -> List[Opportunity]:
        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY is not set.")

        if not signals:
            return []

        signal_map: Dict[str, RawSignal] = {s.id: s for s in signals}
        user_prompt = build_evaluation_prompt(signals)

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": "https://github.com/fbads-opportunity-radar",
            "X-Title": "FBAds Radar",
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": 0.2
        }

        logger.info(f"Sending {len(signals)} signals to OpenRouter model [{self.model}]...")
        resp = requests.post(self.API_URL, json=payload, headers=headers, timeout=50)

        if resp.status_code != 200:
            raise RuntimeError(f"OpenRouter API returned HTTP {resp.status_code}: {resp.text[:300]}")

        data = resp.json()
        choices = data.get("choices", [])
        if not choices:
            raise RuntimeError("OpenRouter returned no choices.")

        content = choices[0].get("message", {}).get("content", "")
        return self._parse_json_response(content, signal_map)

    def _parse_json_response(self, text: str, signal_map: Dict[str, RawSignal]) -> List[Opportunity]:
        cleaned = text.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        elif cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()

        try:
            items = json.loads(cleaned)
            # If model returned {"opportunities": [...]} wrapper:
            if isinstance(items, dict):
                items = items.get("opportunities") or items.get("data") or [items]
        except Exception:
            match = re.search(r'\[\s*\{.*\}\s*\]', cleaned, re.DOTALL)
            if match:
                items = json.loads(match.group(0))
            else:
                raise ValueError(f"Could not parse OpenRouter JSON: {cleaned[:200]}")

        today_str = datetime.utcnow().strftime("%Y-%m-%d")
        opportunities: List[Opportunity] = []

        for item in items:
            sig_id = item.get("signal_id")
            orig_signal = signal_map.get(sig_id)

            track = item.get("track") or (orig_signal.track if orig_signal else "Facebook Ads")
            title = item.get("opportunity_title") or (orig_signal.title if orig_signal else "Untitled Opportunity")
            vertical = item.get("target_vertical", "General DTC / Tech")
            
            demand = int(item.get("demand_score", 6))
            saturation = int(item.get("saturation_score", 4))
            net_score = Opportunity.calculate_net_score(demand, saturation)

            why_unsat = item.get("why_unsaturated", "Market gap in creative angles.")
            angle = item.get("actionable_angle", "Targeted Facebook Ad creative test.")
            source_url = orig_signal.url if orig_signal else "https://google.com"

            opportunities.append(
                Opportunity(
                    date_found=today_str,
                    track=track,
                    title=title,
                    target_vertical=vertical,
                    demand_score=demand,
                    saturation_score=saturation,
                    net_opportunity_score=net_score,
                    why_unsaturated=why_unsat,
                    actionable_angle=angle,
                    source_url=source_url,
                    alert_sent="No",
                    status="New"
                )
            )

        return opportunities
