"""check_data.py - يتأكد أن الحوارات تُقرأ جيداً ويعدّ ما يخص السعادة والحزن."""
import pandas as pd
from backend.config import SPLITS, EMOTIONS

for name in ["train", "val", "test"]:
    df = pd.read_json(SPLITS / f"{name}.jsonl", lines=True)
    two = df[df["emotion"].isin(EMOTIONS)]
    print(f"{name}: الكل = {len(df)} | سعادة وحزن فقط = {len(two)}")
    print(two["emotion"].value_counts().to_string(), "\n")