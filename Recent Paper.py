import pandas as pd

url = "https://raw.githubusercontent.com/Kscey/HZBC/main/catalogGalaxy.csv"
hzbc_df = pd.read_csv(url)

print(hzbc_df.head())
print("\nColumns:", hzbc_df.columns.tolist())