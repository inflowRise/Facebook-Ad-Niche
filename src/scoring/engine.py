from typing import List, Optional
from src.scoring.base import BaseScorer, logger
from src.scoring.gemini import GeminiScorer
from src.scoring.openrouter import OpenRouterScorer
from src.scoring.mock_scorer import MockScorer
from src.models import RawSignal, Opportunity
from config.settings import settings


class OpportunityScoringEngine:
    """
    Orchestrates the resilient scoring pipeline:
    1. Gemini AI (Primary)
    2. OpenRouter free model (Fallback)
    3. MockScorer (Safe offline fallback / dry-run)
    """
    def __init__(self, force_mock: bool = False):
        self.force_mock = force_mock
        self.mock_scorer = MockScorer()

    def score_signals(self, signals: List[RawSignal]) -> List[Opportunity]:
        if not signals:
            return []

        if self.force_mock or settings.mock_mode:
            logger.info("Scoring mode: FORCED MOCK / OFFLINE.")
            return self.mock_scorer.evaluate(signals)

        # 1. Try Gemini Primary
        if settings.gemini_api_key:
            try:
                gemini = GeminiScorer(api_key=settings.gemini_api_key, model=settings.gemini_model)
                logger.info("Attempting primary evaluation with Google Gemini...")
                results = gemini.evaluate(signals)
                if results:
                    logger.info(f"Gemini successfully scored {len(results)} opportunities.")
                    return results
            except Exception as e:
                logger.warning(f"Primary Gemini scoring failed: {e}. Falling back to OpenRouter...")
        else:
            logger.info("No GEMINI_API_KEY detected. Checking OpenRouter fallback...")

        # 2. Try OpenRouter Fallback
        if settings.openrouter_api_key:
            try:
                openrouter = OpenRouterScorer(api_key=settings.openrouter_api_key, model=settings.openrouter_model)
                logger.info("Attempting fallback evaluation with OpenRouter...")
                results = openrouter.evaluate(signals)
                if results:
                    logger.info(f"OpenRouter successfully scored {len(results)} opportunities.")
                    return results
            except Exception as e:
                logger.warning(f"OpenRouter fallback scoring failed: {e}. Falling back to Mock Scorer...")
        else:
            logger.info("No OPENROUTER_API_KEY detected.")

        # 3. Fallback to Mock Scorer
        logger.warning("Falling back to Deterministic Mock Scorer (zero cost / offline mode).")
        return self.mock_scorer.evaluate(signals)
