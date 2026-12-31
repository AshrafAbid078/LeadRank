from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from leadrank_model.features import INTERVAL_FLAG, transformed_fields
from leadrank_model.schema import CATEGORICAL_DOMAINS


def preprocessor(fields: tuple[str, ...]) -> ColumnTransformer:
    columns = transformed_fields(fields)
    categorical = [i for i, field in enumerate(columns) if field in CATEGORICAL_DOMAINS]
    numeric = [
        i
        for i, field in enumerate(columns)
        if field not in CATEGORICAL_DOMAINS and field != INTERVAL_FLAG
    ]
    transforms = []
    if numeric:
        numeric_pipeline = Pipeline(
            [
                ("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
                ("scale", StandardScaler()),
            ]
        )
        transforms.append(("numeric", numeric_pipeline, numeric))
    if categorical:
        transforms.append(("category", OneHotEncoder(handle_unknown="ignore"), categorical))
    if INTERVAL_FLAG in columns:
        transforms.append(("history", "passthrough", [columns.index(INTERVAL_FLAG)]))
    return ColumnTransformer(transforms)
