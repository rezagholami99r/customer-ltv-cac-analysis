"""Retrieve the original UCI workbook and convert both sheets to a local CSV."""
from pathlib import Path
import argparse
import hashlib
import urllib.request
import zipfile
import pandas as pd

URL="https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"

def download(directory: Path, expected_sha: str | None=None):
    directory.mkdir(parents=True,exist_ok=True)
    archive=directory/"online_retail_II.zip"
    if not archive.exists():
        temporary=archive.with_suffix(".part")
        urllib.request.urlretrieve(URL,temporary)
        temporary.replace(archive)
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    if expected_sha and digest!=expected_sha:
        raise ValueError(f"UCI archive checksum changed: {digest}")
    with zipfile.ZipFile(archive) as z, z.open("online_retail_II.xlsx") as f:
        sheets=pd.read_excel(f,sheet_name=None,engine="openpyxl")
    df=pd.concat([v.assign(**{"Source Sheet":k}) for k,v in sheets.items()],ignore_index=True)
    print(f"Archive SHA256: {digest}; sheets: {[(k,len(v)) for k,v in sheets.items()]}; rows: {len(df)}")
    path=directory/"online_retail_II.csv"
    df.to_csv(path,index=False)
    return path

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--directory",type=Path,default=Path("data"))
    p.add_argument("--sha256")
    a=p.parse_args()
    download(a.directory,a.sha256)
