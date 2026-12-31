CATEGORICAL_DOMAINS = {
    name: tuple(values.split())
    for name, values in {
        "job": "admin. blue-collar entrepreneur housemaid management retired self-employed services student technician unemployed unknown",
        "marital": "divorced married single unknown",
        "education": "basic.4y basic.6y basic.9y high.school illiterate professional.course university.degree unknown",
        "default": "yes no unknown",
        "housing": "yes no unknown",
        "loan": "yes no unknown",
        "poutcome": "failure nonexistent success",
        "contact": "cellular telephone",
        "month": "jan feb mar apr may jun jul aug sep oct nov dec",
        "day_of_week": "mon tue wed thu fri",
    }.items()
}
INTEGER_MINIMUMS = {"age": 1, "pdays": 0, "previous": 0}
ECONOMIC_FIELDS = ("emp.var.rate", "cons.price.idx", "cons.conf.idx", "euribor3m", "nr.employed")

SET_A = (
    "age",
    "job",
    "marital",
    "education",
    "default",
    "housing",
    "loan",
    "pdays",
    "previous",
    "poutcome",
)
SET_B = (*SET_A, "contact", "month", "day_of_week", *ECONOMIC_FIELDS)
FEATURE_SETS = {"a": SET_A, "b": SET_B}
EXCLUDED = {"duration", "campaign", "y", "row_ordinal", "customer_id", "do_not_contact"}
NO_RECORDED_INTERVAL = 999


def validate_fields(fields: tuple[str, ...]) -> None:
    if not fields or len(fields) != len(set(fields)) or not set(fields) <= set(SET_B):
        raise ValueError("Feature list must contain distinct allowed fields.")
