"""Treasury auctions are dated by the sale, not the announcement or the issue date. Offline, from real records."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

import sources as src

TERMS = ["2-Year", "5-Year", "10-Year", "30-Year"]
# TreasuryDirect's own record for the 10-year reopening sold Dec 8, 2026
DEC8 = {"cusip": "91282CRX1", "securityType": "Note", "type": "Note", "securityTerm": "9-Year 11-Month",
        "originalSecurityTerm": "10-Year", "auctionDate": None, "announcementDate": "2026-12-03T00:00:00",
        "competitiveAuctionCloseDate": "2026-12-08T00:00:00", "issueDate": "2026-12-15T00:00:00", "highYield": "4.977",
        "bidToCoverRatio": "2.64", "offeringAmount": "39000000000", "indirectBiddersCompetitiveParAwarded": "28470252400",
        "subtotalCompetitiveParAwardedInsideOfOfferingAmount": "38785052400", "grandTotalParAwarded": "39000052500"}
# The Oct 7, 2026 10-year as each source reports it
OCT7_TD = {**DEC8, "cusip": "91282CRF0", "announcementDate": "2026-10-01T00:00:00", "highYield": "4.9",
           "competitiveAuctionCloseDate": "2026-10-07T00:00:00", "issueDate": "2026-10-15T00:00:00", "bidToCoverRatio": "2.77",
           "indirectBiddersCompetitiveParAwarded": "31063238000",
           "subtotalCompetitiveParAwardedInsideOfOfferingAmount": "38665438000", "grandTotalParAwarded": "39926321900"}
OCT7_FD = {"cusip": "91282CRF0", "security_type": "Note", "original_security_term": "10-Year", "record_date": "2026-10-15",
           "auction_date": "2026-10-07", "issue_date": "2026-10-15", "announcemt_date": "2026-10-01", "high_yield": "4.9",
           "bid_to_cover_ratio": "2.770000", "offering_amt": "39000000000", "indirect_bidder_accepted": "31063238000",
           "comp_accepted": "38665438000", "total_accepted": "39926321900"}


def test_dec_8_ten_year():
    r = src.parse_treasurydirect([DEC8], TERMS).iloc[0]
    assert r["auction_date"] == pd.Timestamp("2026-12-08") and r["issue_date"] == pd.Timestamp("2026-12-15")
    assert (r["high_yield"], r["bid_to_cover"], r["offering_bn"]) == (4.977, 2.64, 39.0)
    assert round(r["indirect_pct"], 1) == 73.4


def test_both_sources_agree_so_one_auction_is_one_row():
    a, b = src.parse_treasurydirect([OCT7_TD], TERMS), src.parse_auctions({"data": [OCT7_FD]}, TERMS)
    cols = ["term", "auction_date", "issue_date", "high_yield", "bid_to_cover", "indirect_pct"]
    pd.testing.assert_frame_equal(a[cols], b[cols])
    assert round(a.loc[0, "indirect_pct"], 1) == 80.3                 # not 77.8, which counts the Fed's rollover


def test_no_sale_date_means_no_row():
    assert src.parse_treasurydirect([{**DEC8, "competitiveAuctionCloseDate": None}], TERMS).empty
    assert src.parse_auctions({"data": [{**OCT7_FD, "auction_date": "null"}]}, TERMS).empty


def test_tips_and_floaters_are_not_ordinary_notes():
    fd = [{**OCT7_FD, "inflation_index_security": "Yes", "high_yield": "2.6530"}, {**OCT7_FD, "floating_rate": "Yes"}]
    assert src.parse_auctions({"data": fd}, TERMS).empty
    assert src.parse_treasurydirect([{**DEC8, "type": "TIPS"}], TERMS).empty
