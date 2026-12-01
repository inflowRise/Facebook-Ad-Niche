import json
import re
import requests
from datetime import datetime
from typing import List, Dict
from src.scoring.base import BaseScorer, logger
from src.scoring.prompts import SYSTEM_PROMPT, build_evaluation_prompt
from src.models import RawSignal, Opportunity


class GeminiScorer(BaseScorer):
    API_URL_TEMPLATE = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    FALLBACK_MODELS = [
        "gemini-3-flash-preview",
        "gemini-3.8-flash",
        "gemini-3.1-flash-lite",
    ]
    BATCH_SIZE = 15

    def __init__(self, api_key: str, model: str = "gemini-3-flash-preview"):
        super().__init__(name="Google-Gemini")
        self.api_key = api_key
        self.model = model

    def evaluate(self, signals: List[RawSignal]) -> List[Opportunity]:
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is not set.")

        if not signals:
            return []

        all_opportunities: List[Opportunity] = []
        for start in range(0, len(signals), self.BATCH_SIZE):
            batch = signals[start : start + self.BATCH_SIZE]
            batch_opps = self._evaluate_batch(batch)
            all_opportunities.extend(batch_opps)

        return all_opportunities

    def _evaluate_batch(self, signals: List[RawSignal]) -> List[Opportunity]:
        signal_map: Dict[str, RawSignal] = {s.id: s for s in signals}
        user_prompt = build_evaluation_prompt(signals)

        payload = {
            "system_instruction": {
                "parts": [{"text": SYSTEM_PROMPT}]
            },
            "contents": [
                {
                    "parts": [{"text": user_prompt}]
                }
            ],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.2
            }
        }

        candidate_models = [self.model] + [m for m in self.FALLBACK_MODELS if m != self.model]
        last_error: Exception | None = None

        for model_name in candidate_models:
            endpoint = self.API_URL_TEMPLATE.format(model=model_name, key=self.api_key)
            logger.info(f"Sending {len(signals)} signals to Gemini model [{model_name}]...")
            try:
                resp = requests.post(
                    endpoint,
                    json=payload,
                    headers={"Content-Type": "application/json"},
                    timeout=60,
                )
            except requests.RequestException as e:
                logger.warning(f"Gemini model [{model_name}] request error: {e}")
                last_error = e
                continue

            if resp.status_code != 200:
                err_msg = f"Gemini API ({model_name}) returned HTTP {resp.status_code}: {resp.text[:250]}"
                logger.warning(err_msg)
                last_error = RuntimeError(err_msg)
                if resp.status_code in (404, 429, 500, 503):
                    continue
                raise last_error

            res_json = resp.json()
            candidates = res_json.get("candidates", [])
            if not candidates:
                last_error = RuntimeError(f"Gemini ({model_name}) returned empty candidates.")
                continue

            parts = candidates[0].get("content", {}).get("parts", [])
            text_parts = [p.get("text", "") for p in parts if p.get("text") and not p.get("thought")]
            text_content = "\n".join(text_parts) if text_parts else ""
            return self._parse_json_response(text_content, signal_map)

        raise last_error or RuntimeError("All Gemini models failed.")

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
        except Exception as e:
            match = re.search(r'\[\s*\{.*\}\s*\]', cleaned, re.DOTALL)
            if match:
                items = json.loads(match.group(0))
            else:
                raise ValueError(f"Could not parse Gemini JSON response: {e}")

        today_str = datetime.utcnow().strftime("%Y-%m-%d")
        opportunities: List[Opportunity] = []

        for item in items:
            sig_id = item.get("signal_id")
            orig_signal = signal_map.get(sig_id)

            track = item.get("track") or (orig_signal.track if orig_signal else "Facebook Ads")
            title = item.get("opportunity_title") or (orig_signal.title if orig_signal else "Untitled Opportunity")
            vertical = item.get("target_vertical", "General DTC / Tech")
            
            demand = int(item.get("demand_score", 5))
            saturation = int(item.get("saturation_score", 5))
            net_score = Opportunity.calculate_net_score(demand, saturation)

            why_unsat = item.get("why_unsaturated", "Low competition with modern ad creative.")
            angle = item.get("actionable_angle", "Direct response video ad with pain-point hook.")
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
