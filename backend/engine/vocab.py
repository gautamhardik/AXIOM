"""Vocabulary used by the deterministic question parser."""

from __future__ import annotations

STATE_NAMES = {
    "acre": "AC",
    "alagoas": "AL",
    "amapa": "AP",
    "amazonas": "AM",
    "bahia": "BA",
    "ceara": "CE",
    "distrito federal": "DF",
    "brasilia": "DF",
    "espirito santo": "ES",
    "goias": "GO",
    "maranhao": "MA",
    "mato grosso do sul": "MS",
    "mato grosso": "MT",
    "minas gerais": "MG",
    "minas": "MG",
    "para": "PA",
    "paraiba": "PB",
    "parana": "PR",
    "pernambuco": "PE",
    "piaui": "PI",
    "rio de janeiro": "RJ",
    "rio": "RJ",
    "rio grande do norte": "RN",
    "rio grande do sul": "RS",
    "rondonia": "RO",
    "roraima": "RR",
    "santa catarina": "SC",
    "sao paulo": "SP",
    "sergipe": "SE",
    "tocantins": "TO",
}
# Full names that are also ordinary words need extra context to count as a state.
AMBIGUOUS_STATE_NAMES = {"para", "minas"}

# IBGE macro-regions.
REGIONS = {
    "north": ("North region", ["AC", "AM", "AP", "PA", "RO", "RR", "TO"]),
    "northeast": ("Northeast region", ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"]),
    "center west": ("Center-West region", ["DF", "GO", "MS", "MT"]),
    "southeast": ("Southeast region", ["ES", "MG", "RJ", "SP"]),
    "south": ("South region", ["PR", "RS", "SC"]),
}
REGION_ALIASES = {
    "north": "north",
    "northern": "north",
    "northeast": "northeast",
    "north east": "northeast",
    "northeastern": "northeast",
    "nordeste": "northeast",
    "center west": "center west",
    "centre west": "center west",
    "central west": "center west",
    "midwest": "center west",
    "mid west": "center west",
    "centro oeste": "center west",
    "southeast": "southeast",
    "south east": "southeast",
    "southeastern": "southeast",
    "sudeste": "southeast",
    "south": "south",
    "southern": "south",
}

# Friendly category words -> English category names in the dataset.
CATEGORY_GROUPS = {
    "electronics": [
        "electronics",
        "computers_accessories",
        "computers",
        "telephony",
        "fixed_telephony",
        "audio",
        "tablets_printing_image",
        "consoles_games",
    ],
    "computers": ["computers_accessories", "computers", "pc_gamer"],
    "phones": ["telephony", "fixed_telephony"],
    "phone": ["telephony", "fixed_telephony"],
    "mobile": ["telephony"],
    "beauty": ["health_beauty", "perfumery"],
    "health": ["health_beauty"],
    "cosmetics": ["health_beauty", "perfumery"],
    "perfume": ["perfumery"],
    "watches": ["watches_gifts"],
    "gifts": ["watches_gifts"],
    "furniture": [
        "furniture_decor",
        "office_furniture",
        "furniture_living_room",
        "furniture_bedroom",
        "furniture_mattress_and_upholstery",
        "kitchen_dining_laundry_garden_furniture",
    ],
    "decor": ["furniture_decor"],
    "bed": ["bed_bath_table"],
    "bedding": ["bed_bath_table"],
    "home": [
        "housewares",
        "home_appliances",
        "home_appliances_2",
        "home_construction",
        "home_confort",
        "home_comfort_2",
        "furniture_decor",
        "bed_bath_table",
    ],
    "housewares": ["housewares"],
    "appliances": ["home_appliances", "home_appliances_2", "small_appliances", "small_appliances_home_oven_and_coffee"],
    "kitchen": ["housewares", "small_appliances_home_oven_and_coffee", "portable_kitchen_food_processors"],
    "garden": ["garden_tools"],
    "tools": [
        "garden_tools",
        "construction_tools_construction",
        "construction_tools_lights",
        "construction_tools_safety",
        "costruction_tools_garden",
        "costruction_tools_tools",
    ],
    "construction": [
        "home_construction",
        "construction_tools_construction",
        "construction_tools_lights",
        "construction_tools_safety",
        "costruction_tools_garden",
        "costruction_tools_tools",
    ],
    "sports": ["sports_leisure"],
    "sport": ["sports_leisure"],
    "fitness": ["sports_leisure"],
    "toys": ["toys"],
    "baby": ["baby", "diapers_and_hygiene"],
    "kids": ["toys", "baby", "fashion_childrens_clothes"],
    "fashion": [
        "fashion_bags_accessories",
        "fashion_shoes",
        "fashion_male_clothing",
        "fashio_female_clothing",
        "fashion_underwear_beach",
        "fashion_sport",
        "fashion_childrens_clothes",
    ],
    "clothing": [
        "fashion_male_clothing",
        "fashio_female_clothing",
        "fashion_underwear_beach",
        "fashion_sport",
        "fashion_childrens_clothes",
    ],
    "clothes": [
        "fashion_male_clothing",
        "fashio_female_clothing",
        "fashion_underwear_beach",
        "fashion_sport",
        "fashion_childrens_clothes",
    ],
    "shoes": ["fashion_shoes"],
    "bags": ["fashion_bags_accessories", "luggage_accessories"],
    "luggage": ["luggage_accessories"],
    "books": ["books_general_interest", "books_technical", "books_imported"],
    "music": ["musical_instruments", "cds_dvds_musicals", "music"],
    "games": ["consoles_games"],
    "gaming": ["consoles_games", "pc_gamer"],
    "car": ["auto"],
    "cars": ["auto"],
    "automotive": ["auto"],
    "pets": ["pet_shop"],
    "pet": ["pet_shop"],
    "food": ["food", "food_drink"],
    "drinks": ["drinks", "food_drink"],
    "stationery": ["stationery"],
    "office": ["office_furniture", "stationery"],
    "art": ["art", "arts_and_craftmanship"],
    "party": ["party_supplies", "christmas_supplies"],
    "christmas": ["christmas_supplies"],
    "flowers": ["flowers"],
    "cool stuff": ["cool_stuff"],
    # "X and Y" spellings of single categories
    "health and beauty": ["health_beauty"],
    "sports and leisure": ["sports_leisure"],
    "watches and gifts": ["watches_gifts"],
    "computers and accessories": ["computers_accessories"],
    "furniture and decor": ["furniture_decor"],
    "bed bath and table": ["bed_bath_table"],
    "bed and bath": ["bed_bath_table"],
}

NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "fifteen": 15,
    "twenty": 20,
    "fifty": 50,
}

MONTHS = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}

# (pattern, metric). Checked in order; the first match per position wins, so put
# specific phrases before general ones. Patterns are regexes on normalised text.
METRIC_PATTERNS: list[tuple[str, str]] = [
    (
        r"average order value|avg order value|\baov\b|average ticket|avg ticket|average basket value|spend per order|average spend|order value",
        "aov",
    ),
    (r"\bgmv\b|gross merchandise|revenue (including|incl\w*|with|plus) (freight|shipping)|(including|plus|with) (freight|shipping)", "gmv"),
    (r"items per order|units per order|basket size|items in (an|each|the average|a typical) order|average items", "items_per_order"),
    (r"orders per customer|purchases per customer|orders each customer", "orders_per_customer"),
    (
        r"left a review|leave a review|unreviewed|without (a )?reviews?|review rate|reviewed share|share of (orders|customers) (with|that left) (a )?reviews?",
        "review_rate",
    ),
    (r"payment value|amount paid|total paid", "payment_value"),
    (
        r"cheapest (shipping|freight|delivery)|(shipping|freight|delivery) (costs? |fees? |charges? )?(is |are )?(the )?(cheapest|lowest)|lowest (shipping|freight)",
        "avg_freight",
    ),
    (
        r"average (item |product )?price|avg (item |product )?price|price per item|item price|how expensive|most expensive|cheapest",
        "avg_price",
    ),
    (
        r"freight (ratio|share)|freight as (a )?(percent|percentage|share|%)|freight to revenue|shipping as (a )?(percent|percentage|share|%)|freight (as )?(a )?% of",
        "freight_ratio",
    ),
    (
        r"(average|avg|mean) (freight|shipping)( cost| fee| price)?|freight cost|shipping cost|shipping fee|delivery cost|cost of shipping|freight per order|expensive (to ship|shipping)|shipping (is )?expensive",
        "avg_freight",
    ),
    (r"\bfreight\b|shipping charges", "freight"),
    (
        r"repeat|retention|returning customers|come back|came back|loyal|repurchase|churn|buy again|bought again|"
        r"(bought|ordered|purchased|shopped) more than once|more than one order|bought twice|multiple (orders|purchases)",
        "repeat_rate",
    ),
    (r"\bcustomers?\b|\bbuyers?\b|\bshoppers?\b|\bclients?\b", "customers"),
    (
        r"(bad|negative|poor|low|1 star|one star|terrible|awful) (reviews?|ratings?|scores?)|complain|complaints|unhappy|dissatisf|angry",
        "negative_share",
    ),
    (
        r"(good|positive|5 star|five star|great) (reviews?|ratings?)|happy customers|happiest|unhappiest|satisfied|satisfaction rate",
        "positive_share",
    ),
    (
        r"most reviewed|least reviewed|number of reviews|how many reviews|review (count|volume)|reviews? received|count of reviews",
        "reviews",
    ),
    (r"reviews?|ratings?|\brated\b|satisfaction|\bstars?\b|review score|\bnps\b|feedback|sentiment", "avg_review"),
    (r"how (many days )?late|days late|delay(s|ed)? (in days|length)|average delay|avg delay|length of (the )?delays?", "avg_days_late"),
    (
        r"(how many|number of|count of|total) (orders? )?(were |was |are |arrived |delivered )*(late|delayed)|late (orders|deliveries) (count|number)|(how many|number of|count of) late|(most|fewest|least|more|fewer) (late|delayed) (orders|deliveries)",
        "late_orders",
    ),
    (
        r"on time|on-time|punctual|punctuality|meet(s|ing)? (the )?(estimate|deadline)|delivered late|late deliver|deliver(ed|ies|y)? late|\blate\b|lateness|late rate",
        "late_or_ontime",
    ),
    (r"\bdelays?\b|\bdelayed\b", "late_or_ontime"),
    (
        r"delivery (time|times|speed|days|duration)|shipping (time|speed)|how long|days to deliver|time to deliver|fast(er|est)? deliver|slow(er|est)? deliver|deliver(s|y|ed)? fast|deliver(s|y|ed)? slow|transit time|\bfastest\b|\bslowest\b|\bquickest\b|lead time",
        "avg_delivery_days",
    ),
    (r"delivery performance|deliver(y|ies) (are|is)|logistics|shipping performance|fulfil+ment|deliver(y|ies)\b", "delivery"),
    (r"best[- ]selling|top[- ]selling|most sold|sells? the most|sold the most|most popular", "orders"),
    (r"\bitems?\b|units? sold|products sold|quantity", "items"),
    (r"\borders?\b|order volume|number of (sales|purchases)|purchases|transactions|how many sales|sales volume|\bvolume\b", "orders"),
    (r"revenue|\bsales\b|\bsold\b|earn|turnover|income|money|made|\bsell\b|selling|top ?line|takings|business", "revenue"),
]

OUT_OF_SCOPE: list[tuple[str, str]] = [
    (
        r"profit|margin|\bcogs\b|cost of goods|net income|ebitda|operating cost|expenses?\b",
        "Profit and margins aren't in the Olist data: it has sale prices and freight, but no product costs or expenses.",
    ),
    (
        r"marketing|ad spend|advertis|\bads\b|campaign|\bcac\b|acquisition cost|\broas\b|\bctr\b|click",
        "Marketing spend, campaigns and acquisition costs aren't tracked in the Olist data.",
    ),
    (
        r"lifetime value|\bltv\b|\bclv\b",
        "Customer lifetime value isn't modelled here, but I can show repeat-purchase rates and average order value.",
    ),
    (r"inventory|stock level|in stock|out of stock|warehouse", "Inventory and stock levels aren't part of the Olist data."),
    (
        r"\bage\b|gender|income bracket|demographic|ethnicity",
        "Customer demographics (age, gender, income) aren't in the dataset; customers are identified only by city and state.",
    ),
    (
        r"website|web traffic|sessions|page ?views|conversion rate|bounce rate|cart abandon|abandoned cart",
        "Website traffic, sessions and conversion rates aren't in the Olist data; it only contains placed orders.",
    ),
    (
        r"refund|return rate|returned (items|orders)|chargeback",
        "Returns and refunds aren't recorded in the dataset. Ask about canceled orders or bad-review rates instead.",
    ),
    (r"employee|staff|salary|headcount", "Employee and staffing data isn't part of this dataset."),
    (
        r"\b(top|best|biggest|largest|most valuable|highest spending) (\d+ )?(customers|buyers|clients|shoppers)\b|who are (our|the) (top|best|biggest) customers|customers? (ranked )?by (spend|spending|revenue)",
        "Customer-level rankings aren't offered: customers are anonymous IDs in this dataset. I can show customers by state, repeat-purchase rates, orders per customer or average order value.",
    ),
    (
        r"stock price|share price|bitcoin|crypto|weather|exchange rate",
        "That's outside this dataset, which covers Olist marketplace orders from 2016 to 2018.",
    ),
    (
        r"forecast|predict|projection|project(ed)? (sales|revenue|growth)|next (year|month|quarter)|\b2019\b|\b2020\b|future",
        "The dataset is historical (Sep 2016 to Aug 2018), so I don't produce forecasts. I can show the historical trend and growth rates you could extrapolate from.",
    ),
]

WRITE_REQUEST = (
    r"^\s*(delete|drop|truncate|insert|update|alter|remove|wipe|modify)\b.*\b(table|tables|orders|data|database|rows|records|customers)\b"
    r"|\b(drop|truncate|alter)\s+table\b"
)
WRITE_MESSAGE = "AXIOM has read-only access to the data, so it can't change or delete anything. Ask a question about the orders instead."

GREETING = r"^(hi|hello|hey|hiya|yo|good (morning|afternoon|evening)|greetings|howdy|sup)\b[\s!.?]*$"
THANKS = r"^(thanks|thank you|thx|ty|cheers|great|awesome|perfect|nice|cool|ok|okay)\b[\s!.?]*$"
HELP = r"^(help|what can you do|what do you do|who are you|what are you|how do you work|what can i ask|how does this work|what questions can i ask|examples?)\b"
