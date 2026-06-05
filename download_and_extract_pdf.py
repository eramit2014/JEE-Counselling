import requests
import fitz  # PyMuPDF
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

pdf_url = "https://cdnbbsr.s3waas.gov.in/s32eefd571ad72f6712a22e6f6636f0b4c/uploads/2025/07/2025070335.pdf"
pdf_path = "cg_cutoff_r1.pdf"

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

try:
    print(f"Downloading PDF from: {pdf_url}...")
    res = requests.get(pdf_url, headers=headers, verify=False, timeout=60)
    res.raise_for_status()
    with open(pdf_path, 'wb') as f:
        f.write(res.content)
    print("Download complete.")
    
    # Extract text from first 5 pages
    doc = fitz.open(pdf_path)
    print(f"Total pages: {len(doc)}")
    
    with open("cg_cutoff_text.txt", "w", encoding="utf-8") as f_out:
        for p_idx in range(min(5, len(doc))):
            page = doc[p_idx]
            text = page.get_text()
            f_out.write(f"\n--- PAGE {p_idx+1} ---\n")
            f_out.write(text)
            
    print("Extracted first 5 pages to cg_cutoff_text.txt")

except Exception as e:
    print("Error:", e)
