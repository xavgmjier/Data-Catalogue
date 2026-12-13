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


@pytest.mark.parametrize(
    ("name", "description", "expected"),
    [
        (
            "Customer Transactions",
            (
                "Contains daily transaction records including transaction ID, customer ID, "
                "amount, currency, and timestamp."
            ),
            "A daily dataset of transaction records covering transaction ID, customer ID, "
            "amount, currency and timestamp.",
        ),
        (
            "Product Inventory",
            (
                "Snapshot of warehouse stock levels by SKU, including product name, quantity "
                "on hand, and reorder threshold."
            ),
            "A snapshot of warehouse stock levels by SKU covering product name, quantity "
            "on hand and reorder threshold.",
        ),
        (
            "Employee Directory",
            (
                "List of current employees with name, department, role, and office location. "
                "Updated weekly."
            ),
            "A weekly list of current employees covering name, department, role and "
            "office location.",
        ),
    ],
)
async def test_seed_descriptions_rebuild_their_summaries(
    name: str, description: str, expected: str
) -> None:
    assert await summary_of(name, description) == expected


async def test_a_leading_frequency_word_is_not_repeated_in_the_subject() -> None:
    # No connector, so the subject carries over without any details.
    assert await summary_of("Sensor Events", "Hourly extract of sensor events.") == (
        "An hourly extract of sensor events."
    )


async def test_a_kind_without_a_connector_has_no_details() -> None:
    assert (
        await summary_of(
            "Support Archive",
            "Archive of closed support tickets with ticket ID and resolution time.",
        )
        == "An archive of closed support tickets covering ticket ID and resolution time."
    )


async def test_detail_lists_are_capped_at_five_items() -> None:
    summary = await summary_of(
        "Item List",
        "Snapshot of items including alpha, bravo, charlie, delta, echo, foxtrot and golf.",
    )

    assert summary == "A snapshot of items covering alpha, bravo, charlie, delta and echo."


async def test_duplicate_details_appear_once() -> None:
    # The leading "or " is stripped and the case-insensitive duplicates go.
    summary = await summary_of("Price Feed", "Feed of prices including USD, usd, or EUR and USD.")

    assert summary == "A feed of prices covering USD and EUR."


async def test_very_long_detail_lists_are_shortened_from_the_end() -> None:
    description = (
        "Daily export of interesting things including extremely long detail number 01 "
        "for the summary, extremely long detail number 02 for the summary, extremely "
        "long detail number 03 for the summary, extremely long detail number 04 for "
        "the summary and extremely long detail number 05 for the summary."
    )

    summary = await summary_of("Long Details", description)

    assert summary.startswith("A daily export of interesting things covering")
    assert len(summary) <= 160
    assert summary.endswith(".")
    assert "detail number 01" in summary
    assert "detail number 02" in summary
    assert "detail number 03" not in summary


async def test_a_description_without_the_pattern_uses_the_fallback() -> None:
    summary = await summary_of("Weather Observations", "Weather station readings across the UK.")

    assert summary == "Weather station readings across the UK."


async def test_an_empty_description_falls_back_to_the_name() -> None:
    summary = await summary_of("Weather Observations", "")

    assert summary == "Weather Observations."


async def test_a_whitespace_only_description_falls_back_to_the_name() -> None:
    summary = await summary_of("Weather Observations", "   ")

    assert summary == "Weather Observations."


@pytest.mark.parametrize(
    ("name", "description", "expected"),
    [
        (
            "Customer Transactions",
            (
                "Contains daily transaction records including transaction ID, customer ID, "
                "amount, currency, and timestamp."
            ),
            {"finance", "transactions", "PII", "daily"},
        ),
        (
            "Product Inventory",
            (
                "Snapshot of warehouse stock levels by SKU, including product name, quantity "
                "on hand, and reorder threshold."
            ),
            {"inventory", "operations", "warehouse"},
        ),
        (
            "Employee Directory",
            (
                "List of current employees with name, department, role, and office location. "
                "Updated weekly."
            ),
            {"HR", "PII", "employees", "weekly"},
        ),
    ],
)
async def test_seed_tags_match_the_expected_sets(
    name: str, description: str, expected: set[str]
) -> None:
    assert set(await tags_of(name, description)) == expected


async def test_trader_and_tradeshow_do_not_trigger_the_trade_rule() -> None:
    tags = await tags_of("Trader Notes", "Profiles of each trader at the tradeshow.")

    assert "trading" not in tags
    assert "finance" not in tags


async def test_product_name_does_not_add_pii() -> None:
    tags = await tags_of("Product Inventory", "Snapshot of stock levels by product name and SKU.")

    assert "PII" not in tags


async def test_more_than_three_topics_keep_pii_and_frequency_within_five_tags() -> None:
    tags = await tags_of(
        "Desk Book",
        "Daily trades, settlements and positions for every customer across markets.",
    )

    assert tags == ["trading", "finance", "settlements", "PII", "daily"]


async def test_an_unknown_topic_falls_back_to_name_words() -> None:
    tags = await tags_of(
        "Weather Observations", "Wind speed and direction readings from the shore station."
    )

    assert tags == ["weather", "observations"]


async def test_stop_words_are_never_used_as_fallback_tags() -> None:
    tags = await tags_of("Data Export", "Miscellaneous content.")

    assert tags == []


async def test_fallback_words_need_at_least_three_characters() -> None:
    tags = await tags_of("Q3 Sky Map", "Nothing recognised here.")

    assert tags == ["sky", "map"]


async def test_fallback_words_are_letters_and_digits_only() -> None:
    tags = await tags_of("Don't Care", "Nothing recognised.")

    assert tags == ["care"]


@pytest.mark.parametrize(
    "phrase",
    [
        "customer",
        "CUSTOMERS",
        "employee",
        "staff",
        "email",
        "phone",
        "date of birth",
        "dob",
        "salary",
        "personal",
    ],
)
async def test_pii_words_add_the_pii_tag(phrase: str) -> None:
    tags = await tags_of("Holding", f"Contains {phrase} information.")

    assert "PII" in tags


async def test_frequency_takes_the_first_listed_match() -> None:
    tags = await tags_of("Cadence", "Runs monthly with daily checks.")

    assert tags == ["cadence", "daily"]


# The tests below pin the fallback: none of their descriptions starts with a
# frequency word, a kind word followed by "of", or a contains verb, so the
# rebuilt summary never applies to them.


async def test_abbreviations_do_not_end_the_sentence() -> None:
    summary = await summary_of("Trades", "Trades e.g. confirmed ones. The rest is ignored.")

    assert summary == "Trades e.g. confirmed ones."


async def test_numbers_and_versions_do_not_end_the_sentence() -> None:
    summary = await summary_of("Schema", "Schema v2.1 covers the tables. The rest is ignored.")

    assert summary == "Schema v2.1 covers the tables."


async def test_whitespace_collapses_and_only_the_first_character_is_uppercased() -> None:
    summary = await summary_of("Name", "spaced   oUT\ntext.  More.")

    assert summary == "Spaced oUT text."


async def test_trailing_punctuation_is_replaced_by_a_single_period() -> None:
    summary = await summary_of("Name", "What already?!. More.")

    assert summary == "What already."


async def test_long_first_sentences_are_cut_at_a_word_boundary() -> None:
    description = (
        "Tracking every trade and settlement for each counterparty across all "
        "portfolios including the overnight positions and every single payment "
        "made during the quarter including the failed ones."
    )

    _, summary = await curate("Long Text", description)

    assert len(summary) <= 160
    assert summary.endswith("...")
    assert description.startswith(summary[:-3])
    assert description[len(summary) - 3] == " "


VARIED_CASES: list[tuple[str, str]] = [
    (TEST_PAYLOAD_NAME, TEST_PAYLOAD_DESCRIPTION),
    (
        "Customer Transactions",
        "Contains daily transaction records including transaction ID, customer ID, "
        "amount, currency, and timestamp.",
    ),
    (
        "Product Inventory",
        "Snapshot of warehouse stock levels by SKU, including product name, quantity "
        "on hand, and reorder threshold.",
    ),
    (
        "Employee Directory",
        "List of current employees with name, department, role, and office location. "
        "Updated weekly.",
    ),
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
]


async def test_invariants_hold_for_every_case() -> None:
    for name, description in VARIED_CASES:
        tags, summary = await curate(name, description)

        assert len(tags) <= 5, (name, description)
        assert len({tag.lower() for tag in tags}) == len(tags), (name, description)
        assert all(0 < len(tag) <= 30 for tag in tags), (name, description)
        assert summary, (name, description)
        assert len(summary) <= 160, (name, description)
        assert summary.endswith("."), (name, description)
        assert await curate(name, description) == (tags, summary), (name, description)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "\n\t\n",
        "🔥",
        ".!? e.g. v2.1",
        "x" * 10000,
        "word. " * 3000,
    ],
)
async def test_curate_never_raises(text: str) -> None:
    tags, summary = await curate(text, text)

    assert isinstance(tags, list)
    assert isinstance(summary, str)
    assert summary
