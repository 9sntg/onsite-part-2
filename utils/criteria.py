"""
Structured rules for hard-criteria enforcement (top 5 only, for scalability).

We support only these 5 attributes (the ones that appear most in hard criteria):

  1. required_degrees : list[str]
      Candidate must have at least one of these in deg_degrees.
      Values: "bachelor's", "master's", "mba", "jd", "doctorate", "certificate",
              "high school", "associate" (see VALID_DEGREES).
      → In hard criteria: all 10 configs (JD, MD, MBA, PhD, "higher degree").

  2. min_exp_years_bucket : int
      At least one role must have this many years (exp_years bucket: 1, 3, 5, or 10).
      → In hard criteria: 6 configs ("3+ years", "2+ years", etc.).

  3. title_keywords_any : list[str]
      At least one of these must appear in exp_titles or rerankSummary (case-insensitive).
      → In hard criteria: 7+ configs (lawyer, physician, radiologist, GP, quant, banker, engineer).

  4. fos_keywords_any : list[str]
      At least one must appear in deg_fos or rerankSummary (field of study).
      → In hard criteria: 4 configs (biology, anthropology, mathematics, mechanical).

  5. country_allowed : list[str]
      Candidate's country must be one of these (profile field: country).
      → In hard criteria: 6 configs (U.S., USA/Europe/Canada, U.S. or India, etc.).
"""

# Degree types in the index (normalized; use lowercase for matching).
VALID_DEGREES = {"bachelor's", "master's", "mba", "jd", "doctorate", "certificate", "high school", "associate"}

# Per-config structured rules. Only the 5 attributes above are used.
# Keys match config_path.
STRUCTURED_RULES = {
    "tax_lawyer.yml": {
        "required_degrees": ["jd"],
        "min_exp_years_bucket": 3,
        "title_keywords_any": ["lawyer", "attorney", "legal", "counsel"],
        "country_allowed": ["United States"],
    },
    "junior_corporate_lawyer.yml": {
        "required_degrees": ["jd"],
        "min_exp_years_bucket": 1,
        "title_keywords_any": ["lawyer", "attorney", "legal", "counsel", "corporate"],
        "country_allowed": ["United States", "Canada"],  # USA, Europe, Canada — expand if you have more country values
    },
    "radiology.yml": {
        "required_degrees": ["doctorate"],
        "title_keywords_any": ["radiologist", "radiology", "imaging", "ct", "mri"],
        "country_allowed": ["United States", "India"],
    },
    "doctors_md.yml": {
        "required_degrees": ["doctorate"],
        "min_exp_years_bucket": 1,
        "title_keywords_any": ["physician", "doctor", "gp", "general practitioner", "medical", "clinical"],
        "country_allowed": ["United States"],
    },
    "biology_expert.yml": {
        "required_degrees": ["doctorate"],
        "fos_keywords_any": ["biology", "molecular", "genetics", "cell"],
        "country_allowed": ["United States", "United Kingdom", "Canada"],
    },
    "anthropology.yml": {
        "required_degrees": ["doctorate"],
        "fos_keywords_any": ["anthropology", "sociology", "economics"],
    },
    "mathematics_phd.yml": {
        "required_degrees": ["doctorate"],
        "fos_keywords_any": ["mathematics", "math", "statistics", "statistical"],
        "country_allowed": ["United States", "United Kingdom", "Canada"],
    },
    "quantitative_finance.yml": {
        "required_degrees": ["mba"],
        "min_exp_years_bucket": 3,
        "title_keywords_any": ["quantitative", "risk", "trading", "finance", "investment"],
        "country_allowed": ["United States"],
    },
    "bankers.yml": {
        "required_degrees": ["mba"],
        "min_exp_years_bucket": 1,
        "title_keywords_any": ["banking", "investment", "m&a", "finance", "private equity", "advisory"],
    },
    "mechanical_engineers.yml": {
        "required_degrees": ["master's", "bachelor's", "doctorate"],
        "min_exp_years_bucket": 3,
        "title_keywords_any": ["mechanical", "engineer", "design", "solidworks", "ansys", "cad"],
        "fos_keywords_any": ["mechanical", "engineering"],
    },
}
