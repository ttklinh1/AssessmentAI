"""Cost-control facade used by EmbeddingService; history remains JSONL-backed."""
from app.usage import UsageTracker


class CostController:
    def __init__(self, usage_tracker: UsageTracker | None = None):
        self.usage_tracker = usage_tracker or UsageTracker()

    def check_request(self, texts: list[str]) -> None:
        """Estimate request tokens and reject before calling the paid API."""
        estimated_tokens = self.usage_tracker.estimate_tokens(texts)
        self.usage_tracker.check_budget(estimated_tokens)

    def get_summary(self) -> dict[str, float]:
        return self.usage_tracker.get_usage_summary()
