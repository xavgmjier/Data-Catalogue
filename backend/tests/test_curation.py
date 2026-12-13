"""Tests for the keyword curation mock."""

import pytest

from app.services.curation import curate

TEST_PAYLOAD_NAME = "Trade Confirmations"
TEST_PAYLOAD_DESCRIPTION = (
    "Daily export of confirmed trades including instrument type, counterparty, "
    "notional value, and settlement date."
)
TEST_PAYLOAD_SUMMARY = (
    "A daily export of confirmed trades covering instrument type, counterparty, "
    "notional value and settlement date."
)

# (name, description, expected tag set, expected exact summary) over the seeds.
SEED_CASES = [
    pytest.param(
        "Customer Transactions",
        "Contains daily transaction records including transaction ID, customer ID, "
        "amount, currency, and timestamp.",
        {"finance", "transactions", "PII", "daily"},
        "A daily dataset of transaction records covering transaction ID, customer ID, "
        "amount, currency and timestamp.",
        id="customer transactions",
    ),
    pytest.param(
        "Product Inventory",
        "Snapshot of warehouse stock levels by SKU, including product name, quantity "
        "on hand, and reorder threshold.",
        {"inventory", "operations", "warehouse"},
        "A snapshot of warehouse stock levels by SKU covering product name, quantity "
        "on hand and reorder threshold.",
        id="product inventory",
    ),
    pytest.param(
        "Employee Directory",
        "List of current employees with name, department, role, and office location. "
        "Updated weekly.",
        {"HR", "PII", "employees", "weekly"},
        "A weekly list of current employees covering name, department, role and office location.",
        id="employee directory",
    ),
]

# (name, description, expected summary) for the details rules.
DETAILS_CASES = [
    # No connector, so no details; "hourly" still gets the "An" article.
    pytest.param(
        "Sensor Events",
        "Hourly extract of sensor events.",
        "An hourly extract of sensor events.",
        id="no details",
    ),
    pytest.param(
        "Support Archive",
        "Archive of closed support tickets with ticket ID and resolution time.",
        "An archive of closed support tickets covering ticket ID and resolution time.",
        id="details after a connector",
    ),
    pytest.param(
        "Item List",
        "Snapshot of items including alpha, bravo, charlie, delta, echo, foxtrot and golf.",
        "A snapshot of items covering alpha, bravo, charlie, delta and echo.",
        id="capped at five details",
    ),
    pytest.param(
        "Price Feed",
        "Feed of prices including USD, usd, or EUR and USD.",
        "A feed of prices covering USD and EUR.",
        id="duplicates appear once",
    ),
    pytest.param(
        "Long Details",
        "Daily export of interesting things including extremely long detail number 01 "
        "for the summary, extremely long detail number 02 for the summary, extremely "
        "long detail number 03 for the summary, extremely long detail number 04 for "
        "the summary and extremely long detail number 05 for the summary.",
        "A daily export of interesting things covering extremely long detail number 01 "
        "for the summary and extremely long detail number 02 for the summary.",
        id="shortened from the end",
    ),
]

# (name, description, expected summary) for descriptions without the pattern.
FALLBACK_CASES = [
    pytest.param(
        "Weather Observations",
        "Weather station readings across the UK.",
        "Weather station readings across the UK.",
        id="no pattern",
    ),
    pytest.param("Weather Observations", "", "Weather Observations.", id="empty description"),
    pytest.param("Weather Observations", "   ", "Weather Observations.", id="whitespace only"),
    # A first sentence (or name) without a single letter or digit says nothing.
    pytest.param("Raw Feed", "???", "Raw Feed.", id="sentence without letters or digits"),
    pytest.param("???", "???", "No summary available.", id="nothing to summarise"),
]

# (description, expected summary) for the fallback cleanup rules.
CLEANUP_CASES = [
    pytest.param(
        "Trades e.g. confirmed ones. The rest is ignored.",
        "Trades e.g. confirmed ones.",
        id="abbreviations do not end the sentence",
    ),
    pytest.param(
        "Schema v2.1 covers the tables. The rest is ignored.",
        "Schema v2.1 covers the tables.",
        id="numbers and versions do not end the sentence",
    ),
    pytest.param(
        "spaced   oUT\ntext.  More.",
        "Spaced oUT text.",
        id="whitespace collapses and only the first character is uppercased",
    ),
    pytest.param(
        "What already?!. More.",
        "What already.",
        id="trailing punctuation is replaced by a single period",
    ),
    pytest.param(
        "Tracking every trade and settlement for each counterparty across all "
        "portfolios including the overnight positions and every single payment "
        "made during the quarter including the failed ones.",
        "Tracking every trade and settlement for each counterparty across all "
        "portfolios including the overnight positions and every single payment "
        "made during the...",
        id="long sentences are cut at a word boundary",
    ),
]

# (name, description, expected tags) for the name-word fallback rules.
FALLBACK_TAG_CASES = [
    pytest.param(
        "Weather Observations",
        "Wind speed and direction readings from the shore station.",
        ["weather", "observations"],
        id="unknown topic falls back to name words",
    ),
    pytest.param("Data Export", "Miscellaneous content.", [], id="stop words are never tags"),
    pytest.param("Q3 Sky Map", "Nothing recognised here.", ["sky", "map"], id="minimum length"),
    pytest.param("Don't Care", "Nothing recognised.", ["care"], id="letters and digits only"),
]

VARIED_CASES: list[tuple[str, str]] = [
    (TEST_PAYLOAD_NAME, TEST_PAYLOAD_DESCRIPTION),
    ("Weather Observations", "Wind speed and direction readings from the shore station."),
    ("Trader Notes", "Profiles of each trader at the tradeshow."),
    ("Payments Ledger", "Monthly payments and remittances recorded in the billing ledger."),
    ("Desk Book", "Trades and transactions by desk, daily."),
    ("Risk Monitor", "Risk metrics and audit trails for compliance teams. Updated hourly."),
    ("Support Desk", "Customer support tickets and feedback surveys, weekly."),
    ("Marketing Hub", "Campaign metrics and marketing events, daily digest."),
    ("Supply Chain", "Suppliers, vendors and procurement shipments with logistics, quarterly."),
    ("Bond Portfolio", "Equity and bond holdings plus securities positions, monthly review."),
    ("Pricing Engine", "Market prices and quotes for regulated instruments, refreshed daily."),
    ("Sales Orders", "Revenue by order and orders, export daily."),
    ("HR Files", "Headcount and payroll for staff, weekly."),
    ("Empty Words", "The and for with."),
    ("Q3 Numbers", "v3.5 figures, second sentence ignored."),
    ("Data Export", "Miscellaneous content."),
    ("", ""),
    ("   ", "   "),
    ("🔥 emoji", "🔥🔥🔥 daily"),
    ("Long name", "x" * 10000),
    # The never-raises inputs from the old dedicated test.
    ("\n\t\n", "\n\t\n"),
    (".!? e.g. v2.1", ".!? e.g. v2.1"),
    # No letter or digit anywhere.
    ("Raw Feed", "???"),
    ("???", "???"),
]


async def tags_of(name: str, description: str) -> list[str]:
    """The tags the curator produces for this name and description."""
    return (await curate(name, description))[0]


async def summary_of(name: str, description: str) -> str:
    """The summary the curator produces for this name and description."""
    return (await curate(name, description))[1]


async def test_payload_tags_and_summary() -> None:
    tags, summary = await curate(TEST_PAYLOAD_NAME, TEST_PAYLOAD_DESCRIPTION)

    assert tags == ["trading", "finance", "settlements", "daily"]
    assert summary == TEST_PAYLOAD_SUMMARY


@pytest.mark.parametrize(("name", "description", "expected_tags", "expected_summary"), SEED_CASES)
async def test_seed_tags_and_summaries_match_the_brief(
    name: str, description: str, expected_tags: set[str], expected_summary: str
) -> None:
    tags, summary = await curate(name, description)

    assert set(tags) == expected_tags
    assert summary == expected_summary


@pytest.mark.parametrize(("name", "description", "expected"), DETAILS_CASES)
async def test_summary_details_rules(name: str, description: str, expected: str) -> None:
    assert await summary_of(name, description) == expected


@pytest.mark.parametrize(("name", "description", "expected"), FALLBACK_CASES)
async def test_summary_falls_back_to_the_first_sentence(
    name: str, description: str, expected: str
) -> None:
    assert await summary_of(name, description) == expected


@pytest.mark.parametrize(("description", "expected"), CLEANUP_CASES)
async def test_fallback_summary_cleanup(description: str, expected: str) -> None:
    assert await summary_of("Name", description) == expected


@pytest.mark.parametrize(("name", "description", "expected"), FALLBACK_TAG_CASES)
async def test_fallback_tags_come_from_the_name(
    name: str, description: str, expected: list[str]
) -> None:
    assert await tags_of(name, description) == expected


async def test_trader_and_tradeshow_do_not_trigger_the_trade_rule() -> None:
    tags = await tags_of("Trader Notes", "Profiles of each trader at the tradeshow.")

    assert "trading" not in tags
    assert "finance" not in tags


async def test_more_than_three_topics_keep_pii_and_frequency_within_five_tags() -> None:
    tags = await tags_of(
        "Desk Book",
        "Daily trades, settlements and positions for every customer across markets.",
    )

    assert tags == ["trading", "finance", "settlements", "PII", "daily"]


@pytest.mark.parametrize(
    "phrase",
    ["CUSTOMERS", "date of birth", "salary", "staff"],
)
async def test_pii_words_add_the_pii_tag(phrase: str) -> None:
    tags = await tags_of("Holding", f"Contains {phrase} information.")

    assert "PII" in tags


async def test_frequency_takes_the_earliest_mention() -> None:
    # "weekly" is mentioned first even though "daily" is listed earlier in the vocabulary.
    tags, summary = await curate("Positions", "Weekly export of positions, refreshed daily.")

    assert tags == ["positions", "weekly"]
    assert summary == "A weekly export of positions, refreshed daily."

    # The name is searched before the description, so "daily" wins here.
    tags = await tags_of("Daily Prices", "Closing prices, refreshed weekly.")

    assert tags == ["pricing", "markets", "daily"]


async def test_invariants_hold_for_every_case() -> None:
    for name, description in VARIED_CASES:
        tags, summary = await curate(name, description)

        assert len(tags) <= 5, (name, description)
        assert len({tag.lower() for tag in tags}) == len(tags), (name, description)
        assert all(0 < len(tag) <= 30 for tag in tags), (name, description)
        assert summary, (name, description)
        assert len(summary) <= 160, (name, description)
        assert summary.endswith("."), (name, description)
        # A summary always says something: at least one letter or digit.
        assert any(character.isalnum() for character in summary), (name, description)
        assert await curate(name, description) == (tags, summary), (name, description)
