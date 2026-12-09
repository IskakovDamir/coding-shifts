"""Names used in the report and the figure.

Country names are those of the WHO Mortality Database country table in who-europe-mcp, as the stored answers carry
them; scripts/scan.py checks them against the answers. Chapter names are short forms of the ICD-10 chapter titles.
"""

from __future__ import annotations

COUNTRY_NAMES = {
    "ALB": "Albania", "AND": "Andorra", "ARM": "Armenia", "AUT": "Austria", "AZE": "Azerbaijan", "BEL": "Belgium",
    "BGR": "Bulgaria", "BIH": "Bosnia and Herzegovina", "BLR": "Belarus", "CHE": "Switzerland", "CYP": "Cyprus",
    "CZE": "Czech Republic", "DEU": "Germany", "DNK": "Denmark", "ESP": "Spain", "EST": "Estonia", "FIN": "Finland",
    "FRA": "France", "GBR": "United Kingdom", "GEO": "Georgia", "GRC": "Greece", "HRV": "Croatia", "HUN": "Hungary",
    "IRL": "Ireland", "ISL": "Iceland", "ISR": "Israel", "ITA": "Italy", "KAZ": "Kazakhstan", "KGZ": "Kyrgyzstan",
    "LTU": "Lithuania", "LUX": "Luxembourg", "LVA": "Latvia", "MCO": "Monaco", "MDA": "Republic of Moldova",
    "MKD": "North Macedonia", "MLT": "Malta", "MNE": "Montenegro", "NLD": "Netherlands", "NOR": "Norway",
    "POL": "Poland", "PRT": "Portugal", "ROU": "Romania", "RUS": "Russian Federation", "SMR": "San Marino",
    "SRB": "Serbia", "SVK": "Slovakia", "SVN": "Slovenia", "SWE": "Sweden", "TJK": "Tajikistan",
    "TKM": "Turkmenistan", "TUR": "Turkey", "UKR": "Ukraine", "UZB": "Uzbekistan",
}  # fmt: skip
CHAPTER_NAMES = {
    "A00-B99": "infectious and parasitic", "C00-D48": "neoplasms", "D50-D89": "blood and immune",
    "E00-E90": "endocrine, nutritional, metabolic", "F00-F99": "mental and behavioural", "G00-G99": "nervous system",
    "H00-H59": "eye", "H60-H95": "ear", "I00-I99": "circulatory", "J00-J99": "respiratory", "K00-K93": "digestive",
    "L00-L99": "skin", "M00-M99": "musculoskeletal", "N00-N99": "genitourinary", "O00-O99": "pregnancy",
    "P00-P96": "perinatal", "Q00-Q99": "congenital", "R00-R99": "ill-defined", "V01-Y98": "external causes",
    "U00-U99": "special purposes (COVID-19)",
}  # fmt: skip
