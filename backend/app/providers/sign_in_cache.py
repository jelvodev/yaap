"""Which subscription connections report a sign-in, without starting their CLI on every request."""

from dataclasses import dataclass, field

from app.providers.registry import ProviderRegistry

# A missing sign-in is asked again after this long, since each check starts a CLI.
SIGN_IN_RECHECK_SECONDS = 30.0
# A sign-in found is asked again after this long, so a sign-out from a terminal is noticed.
SIGNED_IN_RECHECK_SECONDS = 300.0


def recheck_due(signed_in: bool, checked_at: float, now: float) -> bool:
    """Whether an earlier answer is old enough to ask the connection again."""
    return now - checked_at >= (SIGNED_IN_RECHECK_SECONDS if signed_in else SIGN_IN_RECHECK_SECONDS)


@dataclass
class SignInCache:
    """One answer per connection (provider name and connection), shared by everything that asks."""

    answers: dict[tuple[str, str], tuple[bool, float]] = field(default_factory=dict)

    async def signed_in(self, providers: ProviderRegistry, now: float) -> frozenset[tuple[str, str]]:
        """The connections that report a sign-in; each is checked at most once per recheck period."""
        found: set[tuple[str, str]] = set()
        for spec in providers.specs:
            if spec.signed_in is None:
                continue
            key = (spec.name, spec.connection)
            cached = self.answers.get(key)
            if cached is None or recheck_due(cached[0], cached[1], now):
                cached = (await spec.signed_in(), now)
                self.answers[key] = cached
            if cached[0]:
                found.add(key)
        return frozenset(found)
