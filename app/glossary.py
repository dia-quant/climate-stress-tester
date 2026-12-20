"""Plain-language definitions shared with the website (site/src/lib/glossary.ts on the site branch).

TERMS: jargon shown with a one-line definition on hover or focus. ASSUMPTIONS: for each sidebar control,
what it is, why someone would change it, and what changing it reflects.
"""

TERMS: dict[str, dict[str, str]] = {
    "eal": {
        "term": "Expected Annual Loss",
        "def": "The average damage per year, weighing every possible flood or storm by how likely it is. Most "
        "years lose nothing; a rare year loses a lot.",
    },
    "rp100": {
        "term": "1-in-100 Year Event Loss",
        "def": "Damage from an event with a 1% chance of happening in any year. Summed over assets, so it "
        "overstates a single event that hits them all at once.",
    },
    "rp250": {
        "term": "1-in-250 Year Event Loss",
        "def": "Damage from an event with a 0.4% chance in any year: the kind of tail event regulators ask "
        "banks to hold capital against.",
    },
    "bps": {
        "term": "Basis points (bps)",
        "def": "Hundredths of a percent: 100 bps is 1%. A lifetime loss of 250 bps means 2.5% of the money lent "
        "is expected to be lost.",
    },
    "pp": {
        "term": "Percentage points (pp)",
        "def": "The plain difference between two percentages: going from 0.2% to 0.5% is +0.3 pp (but +150%).",
    },
    "dscr": {
        "term": "Debt service coverage ratio (DSCR)",
        "def": "Cash a plant earns in a year divided by the loan payments due that year. Below 1×, it cannot pay "
        "in full from its own earnings.",
    },
    "ltv": {
        "term": "Loan-to-value (LTV)",
        "def": "The loan as a share of what the plant is worth. Above 100%, selling the plant would not repay the "
        "loan.",
    },
    "pd": {
        "term": "Probability of default (PD)",
        "def": "The chance a borrower misses payments within a period, here read off Moody's historical default "
        "rates for its rating.",
    },
    "lgd": {
        "term": "Loss given default (LGD)",
        "def": "The share of the loan lost if the borrower defaults, after selling the collateral. Moody's "
        "average recovery for senior loans is 46.5%.",
    },
    "el": {
        "term": "Expected loss",
        "def": "Probability of default × loss given default × amount owed: the average credit loss, before any "
        "surprise.",
    },
    "lifetime_el": {
        "term": "Lifetime expected loss",
        "def": "Expected loss added up over every year a loan is outstanding, discounted, as a share of "
        "today's lending.",
    },
    "ead": {
        "term": "Exposure",
        "def": "The amount still owed on the loans: what the lender stands to lose before any recovery.",
    },
    "rating": {
        "term": "Climate-adjusted rating",
        "def": "The rating a loan's DSCR implies once climate and carbon costs come off its cash flow, read "
        "from a DSCR-to-rating scale. Not an agency rating.",
    },
    "pass_through": {
        "term": "Pass-through",
        "def": "The share of a new cost a plant can charge on to its buyers. What it cannot pass on "
        "comes out of the cash that services the loan.",
    },
    "ssp245": {
        "term": "SSP2-4.5",
        "def": "The IPCC's middle-of-the-road emissions path: today's policies roughly continue and warming "
        "reaches about 2.7 °C by 2100.",
    },
    "ssp585": {
        "term": "SSP5-8.5",
        "def": "The IPCC's high-emissions path: fossil-fuelled growth and about 4.4 °C of warming by 2100. "
        "Used as a stress case.",
    },
    "ngfs": {
        "term": "NGFS",
        "def": "Network for Greening the Financial System: central banks and supervisors (the RBI among them) "
        "who publish the climate-policy scenarios banks are stress-tested on.",
    },
    "flopros": {
        "term": "FLOPROS",
        "def": "A global database of flood-protection standards: how rare a flood each region's defences are "
        "built to hold back.",
    },
    "return_period": {
        "term": "Return period",
        "def": "How rare an event is: a 100-year flood has a 1% chance each year. It is a probability, not a schedule.",
    },
    "transition": {
        "term": "Transition risk",
        "def": "Losses from the move to a low-carbon economy: carbon prices, falling demand for fossil "
        "power, plants closing early.",
    },
    "physical": {
        "term": "Physical risk",
        "def": "Losses from the climate itself: floods, storms and heat damaging plants or stopping them running.",
    },
    "run_off": {
        "term": "Run-off book",
        "def": "Today's loans are repaid on schedule and are not replaced, so exposure shrinks to zero at maturity.",
    },
    "constant": {
        "term": "Constant book",
        "def": "Loans are refinanced at maturity, so the lender stays exposed to the same plants until 2080 "
        "or default.",
    },
    "haircut": {
        "term": "Collateral haircut",
        "def": "The cut to a plant's value from future climate and carbon costs, added up over its remaining "
        "life and discounted to today.",
    },
    "cdd": {
        "term": "Cooling demand",
        "def": "Cooling degree days: how far and how long temperatures sit above 18 °C. More means more energy "
        "spent keeping people and equipment cool.",
    },
    "work_loss": {
        "term": "Work hours lost",
        "def": "Share of outdoor working hours lost to heat stress, from humidity and temperature, for work "
        "without cooling.",
    },
    "flagged": {
        "term": "Flagged for review",
        "def": "An asset whose modelled loss is implausibly high, usually because of a location or data "
        "error. Check it before trusting it.",
    },
    "uncertainty": {
        "term": "Range, all sources",
        "def": "Low to high loss when the climate model, damage curve and flood defence assumption are "
        "all varied together.",
    },
}

ASSUMPTIONS: dict[str, dict[str, str]] = {
    "transition": {
        "what": "The NGFS climate-policy path: it sets the carbon price each plant pays and how fast "
        "fossil power generation falls. India's own path where NGFS reports one, the world path "
        "elsewhere.",
        "why": "Nobody knows which policy path the world, or India, will take. Supervisors ask banks to "
        "test several rather than bet on one.",
        "reflects": "Towards Net Zero 2050: earlier, steeper carbon prices, more plants closing early and "
        "more defaults. No Transition Scenario isolates physical climate risk.",
    },
    "tariff": {
        "what": "Price each power plant earns per MWh sold, in the portfolio currency. It sets revenue, so it "
        "sets how much debt a plant can carry and how easily it pays.",
        "why": "The default is one illustrative figure, used where the portfolio has no earnings data; real "
        "tariffs differ by state, contract and fuel.",
        "reflects": "A higher tariff means fatter margins that absorb carbon and climate costs. A lower one "
        "leaves thin margins, where small shocks cause defaults.",
    },
    "protection": {
        "what": "How well plants are protected from floods where the portfolio does not say. FLOPROS "
        "Minimum and Maximum are the low and high ends of the database's estimate for each region.",
        "why": "Real defence levels for most plants are unknown. Trying both ends shows how much the "
        "answer depends on that gap; No Flood Defences is the worst case.",
        "reflects": "Better defences stop floods below their design height from doing any damage, so flood "
        "losses and the credit hit fall.",
    },
    "carbonModel": {
        "what": "Which climate-economy model (GCAM, MESSAGEix-GLOBIOM or REMIND-MAgPIE) supplies the "
        "carbon price and fossil generation for the chosen NGFS scenario.",
        "why": "The same scenario gives quite different carbon prices in different models. Switching "
        "shows model uncertainty, separate from policy uncertainty.",
        "reflects": "REMIND-MAgPIE usually prices carbon highest, so losses are highest. The median "
        "picks, per scenario, the model giving the middle lifetime loss for this portfolio, "
        "so the answer does not rest on an outlier.",
    },
    "sizing": {
        "what": "The DSCR each loan is sized to: yearly cash flow divided by yearly loan payments. At 1.5×, a "
        "plant earns 1.5 times what it owes each year.",
        "why": "Project lenders size loans to a target coverage; power lenders typically ask for about "
        "1.3–1.5×. Match it to a lender's credit policy.",
        "reflects": "Higher: smaller loans with more headroom, so costs must rise a lot before payments are "
        "missed. Lower: more leverage and more defaults.",
    },
    "ltv": {
        "what": "Loan-to-value cap: the largest loan allowed as a share of the plant's value. Each loan is the "
        "smaller of this and what the DSCR supports.",
        "why": "A cautious lender lends a smaller share of value; an aggressive one lends more. The default is "
        "illustrative.",
        "reflects": "A lower cap means less debt per plant: fewer defaults, and more collateral to recover from "
        "when one happens.",
    },
    "passContract": {
        "what": "Share of the carbon cost a plant can charge on to buyers for power sold under long-term "
        "contracts (power purchase agreements).",
        "why": "Change-in-law clauses usually let generators recover new taxes, but recovery is often "
        "partial, disputed and late. How a carbon price would be treated is untested.",
        "reflects": "High: distribution companies and consumers bear the carbon cost and plants stay "
        "solvent. Low: the plants, and so their lenders, bear it.",
    },
    "insured": {
        "what": "Share of physical damage (flood and wind) paid by insurance rather than the plant owner.",
        "why": "The default assumes no insurance, a cautious stance. Set it to the borrower's actual cover "
        "where known.",
        "reflects": "More cover moves physical losses off the borrower and off the loan. It does nothing for "
        "carbon costs, which cannot be insured.",
    },
    "tenor": {
        "what": "Years until each loan is fully repaid. Loans start today and are repaid in level payments.",
        "why": "Power project loans commonly run 15–20 years; refinancing or shorter facilities change this.",
        "reflects": "Longer: the loan is still outstanding when carbon prices and climate damage peak, so more "
        "of that risk lands on the lender.",
    },
    "loanBook": {
        "what": "Whether loans are repaid and leave the book (run-off) or are refinanced at maturity and "
        "kept at full size to 2080 (constant).",
        "why": "Run-off asks what today's loans will lose. Constant asks what it costs to keep lending to "
        "these plants as the climate changes.",
        "reflects": "Constant keeps exposure alive into the later, riskier decades, so the loss is larger.",
    },
    "discount": {
        "what": "Rate that turns future yearly climate and carbon costs into one present value, which is "
        "taken off the plant's collateral value.",
        "why": "It stands for the cost of capital for power assets; set it to a lender's own hurdle rate.",
        "reflects": "Lower: far-off costs weigh more today, so collateral shrinks more and losses after a "
        "default grow.",
    },
    "contracted": {
        "what": "Share of each plant's output sold under long-term contracts rather than on the short-term market.",
        "why": "The default, 87%, is India's 2024-25 figure from CERC. Merchant plants, and other "
        "countries, sell more on the market.",
        "reflects": "Contracts pass on more carbon cost than the market, so more contracted sales protect "
        "plants from carbon prices.",
    },
    "life": {
        "what": "Years the plant is expected to keep operating: the span over which yearly climate costs are "
        "added up to cut its collateral value.",
        "why": "An old coal unit may have 5–10 years left; a new one 30 or more. Set it to the fleet you are "
        "looking at.",
        "reflects": "Longer: more years of climate cost are counted, so the collateral cut grows and recoveries fall.",
    },
    "rate": {
        "what": "Interest rate charged on the loans.",
        "why": "Set it to current lending rates for the sector, which move with monetary policy.",
        "reflects": "Higher raises each year's payment, so the same cash covers it less well. But under DSCR "
        "sizing it also shrinks how much is lent, so the effect can go either way.",
    },
    "outputResponse": {
        "what": "How plants share their fuel's falling generation in the NGFS scenario: oldest close "
        "first, all run less equally, or output stays unchanged.",
        "why": "Which plants close is a policy and market outcome: retirement plans, merit order or "
        "across-the-board cuts.",
        "reflects": "Oldest first concentrates closures on old plants. Equal cuts spread lower output "
        "across all. Unchanged tests the carbon price alone. In every case a plant that "
        "cannot cover its fixed costs retires.",
    },
    "passMarket": {
        "what": "Share of the carbon cost recovered on power sold in short-term markets, through higher "
        "exchange prices when fossil plants set the price.",
        "why": "It depends on how often coal sets the market price, which falls as renewables grow.",
        "reflects": "Higher: market buyers absorb more carbon cost. It matters little here because only "
        "about 13% of output is sold this way.",
    },
    "dynamic": {
        "what": "On: a defence keeps its physical height, so a wetter climate overtops it more often. Off: it "
        "keeps protecting against equally rare floods.",
        "why": "Defences are built to a height and rarely raised. Turning it off mimics models that assume "
        "defences are upgraded in step with climate.",
        "reflects": "On is the no-upgrade case and gives higher future losses. Off assumes adaptation keeps pace.",
    },
    "includeFlagged": {
        "what": "Whether assets flagged in Review & Data Quality count toward the portfolio's credit totals.",
        "why": "Flagged assets have implausibly high modelled losses, usually from a location or data "
        "error. Check each before including it.",
        "reflects": "Including them shows the worst case if the flags are genuine; excluding them "
        "stops one data error dominating the totals.",
    },
    "scenario": {
        "what": "The IPCC emissions path driving the climate hazards: SSP2-4.5 (middle of the road) or "
        "SSP5-8.5 (high emissions).",
        "why": "Future emissions are unknown. SSP2-4.5 is close to current policies; SSP5-8.5 is the stress case.",
        "reflects": "SSP5-8.5 brings bigger floods, stronger storms and more heat, so physical losses rise, "
        "mostly after 2050.",
    },
    "horizon": {
        "what": "The year the climate is shown for: 2030, 2050 or 2080.",
        "why": "Near years matter for today's loans; later years matter for long-lived plants and for whoever "
        "keeps lending to them.",
        "reflects": "The further out, the larger the climate change and the wider the range between models.",
    },
    "metric": {
        "what": "Which loss to show: the average per year (Expected Annual Loss) or the damage in one rare "
        "event (1-in-100 or 1-in-250 years).",
        "why": "The average suits pricing and provisioning; rare events suit capital and resilience questions.",
        "reflects": "Event losses are much larger than the yearly average because they are the bad years the "
        "average smooths out.",
    },
    "structure": {
        "what": "Share of an asset's value that a flood can damage (buildings, equipment, stock), used "
        "where the portfolio leaves structure_share blank. Land is not damaged.",
        "why": "A plant's book value includes land and items floods do not reach. If you know the split, set it here.",
        "reflects": "A lower share means the same flood destroys less value, so physical losses fall in proportion.",
    },
}


def assumption_help(key: str, extra: str = "") -> str:
    """Tooltip text (markdown) for a sidebar control."""
    a = ASSUMPTIONS[key]
    text = (
        f"**What it is.** {a['what']}\n\n**Why change it.** {a['why']}\n\n"
        f"**What changing it reflects.** {a['reflects']}"
    )
    return text + (f"\n\n{extra}" if extra else "")
