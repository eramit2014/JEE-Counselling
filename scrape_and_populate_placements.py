import urllib.request
from bs4 import BeautifulSoup
import sqlite3
import re
import os
import copy
from pypdf import PdfReader

db_path = 'josaa_data.db'

# Connect to database
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Create table
cursor.execute("DROP TABLE IF EXISTS nirf_placements_2025")
cursor.execute("""
    CREATE TABLE nirf_placements_2025 (
        institute_id TEXT,
        josaa_name TEXT,
        nirf_name TEXT,
        rank INTEGER,
        ug_graduated INTEGER,
        ug_placed INTEGER,
        ug_placement_pct REAL,
        ug_median_salary REAL,
        ug_higher_studies INTEGER,
        pg_graduated INTEGER,
        pg_placed INTEGER,
        pg_placement_pct REAL,
        pg_median_salary REAL,
        pg_higher_studies INTEGER
    )
""")
conn.commit()

# Retrieve the mappings from institute_nirf_map
cursor.execute("SELECT josaa_name, nirf_name FROM institute_nirf_map")
mappings = cursor.fetchall()
# Create a lookup dictionary: nirf_name -> josaa_name
nirf_to_josaa = {row[1].strip().lower(): row[0] for row in mappings}

url = "https://www.nirfindia.org/Rankings/2025/EngineeringRanking.html"
headers = {'User-Agent': 'Mozilla/5.0'}
req = urllib.request.Request(url, headers=headers)

colleges = []

try:
    print("1. Scraping college list and PDF URLs from NIRF list...")
    with urllib.request.urlopen(req) as response:
        html = response.read()
    soup = BeautifulSoup(html, 'html.parser')
    table = soup.find('table')
    if not table:
        print("Error: NIRF rankings table not found!")
        exit(1)
        
    tbody = table.find('tbody')
    rows = tbody.find_all('tr', recursive=False) if tbody else table.find_all('tr', recursive=False)[1:]
    
    for r in rows:
        cols = r.find_all('td', recursive=False)
        if len(cols) >= 6:
            inst_id = cols[0].text.strip()
            
            # Extract clean name & PDF link
            name_cell = cols[1]
            pdf_link = None
            pdf_el = name_cell.find('a', href=re.compile(r'\.pdf$'))
            if pdf_el:
                pdf_link = pdf_el.get('href')
                
            nc = copy.copy(name_cell)
            for d in nc.find_all('div'):
                d.decompose()
            name = nc.text.strip()
            
            rank = int(cols[5].text.strip())
            
            colleges.append({
                'id': inst_id,
                'name': name,
                'pdf_url': pdf_link,
                'rank': rank
            })
            
    print(f"Scraped {len(colleges)} colleges from list.")
    
except Exception as e:
    print("Error scraping NIRF list:", e)
    exit(1)

def parse_section(text, sec_header):
    start_idx = text.find(sec_header)
    if start_idx == -1:
        start_idx = text.find(sec_header.replace("Years", "Year"))
        if start_idx == -1:
            return None
            
    end_idx = len(text)
    for next_sec in ["UG [5", "PG [", "Ph.D", "Financial Resources", "--- PAGE"]:
        idx = text.find(next_sec, start_idx + 10)
        if idx != -1 and idx < end_idx:
            end_idx = idx
            
    sec_text = text[start_idx:end_idx]
    
    lines = [line.strip() for line in sec_text.split("\n")]
    for idx, line in enumerate(lines):
        if "2023-24" in line:
            record_text = " ".join(lines[idx:idx+5])
            match = re.search(r'2023-24\s+(\d+)\s+(\d+)\s+(\d+)\((.*?)\)\s*(\d+)', record_text)
            if match:
                grad, placed, salary, salary_words, higher = match.groups()
                return int(grad), int(placed), float(salary), int(higher)
            else:
                # Fallback
                tokens = record_text.split()
                if "2023-24" in tokens:
                    yr_idx = tokens.index("2023-24")
                    if len(tokens) > yr_idx + 3:
                        grad = tokens[yr_idx+1]
                        placed = tokens[yr_idx+2]
                        sal_part = tokens[yr_idx+3]
                        salary = "".join([c for c in sal_part.split("(")[0] if c.isdigit()])
                        
                        higher = "0"
                        for t_idx in range(yr_idx + 3, len(tokens)):
                            if ")" in tokens[t_idx]:
                                if t_idx + 1 < len(tokens):
                                    higher = "".join([c for c in tokens[t_idx+1] if c.isdigit()])
                                break
                        return int(grad) if grad.isdigit() else 0, int(placed) if placed.isdigit() else 0, float(salary) if salary.isdigit() else 0.0, int(higher) if higher.isdigit() else 0
    return None

# Loop and download/parse each PDF
parsed_count = 0
for idx, col in enumerate(colleges):
    pdf_url = col['pdf_url']
    if not pdf_url:
        print(f"[{col['rank']}] Skipping {col['name']} (No PDF link).")
        continue
        
    print(f"[{col['rank']}/100] Fetching placements for {col['name']}...")
    
    # Download
    temp_pdf = "temp_download.pdf"
    req_pdf = urllib.request.Request(pdf_url, headers=headers)
    try:
        with urllib.request.urlopen(req_pdf) as response:
            pdf_data = response.read()
        with open(temp_pdf, "wb") as f:
            f.write(pdf_data)
            
        # Parse PDF
        reader = PdfReader(temp_pdf)
        full_text = ""
        for page in reader.pages:
            full_text += page.extract_text() + "\n"
            
        # Extract UG 4 Years Program info
        ug_info = parse_section(full_text, "UG [4 Years Program(s)]: Placement")
        # Extract PG 2 Years Program info
        pg_info = parse_section(full_text, "PG [2 Years Program(s)]: Placement")
        
        # Calculate stats
        ug_grad, ug_placed, ug_salary, ug_higher = ug_info if ug_info else (0, 0, 0.0, 0)
        ug_pct = (ug_placed / ug_grad * 100) if ug_grad > 0 else 0.0
        
        pg_grad, pg_placed, pg_salary, pg_higher = pg_info if pg_info else (0, 0, 0.0, 0)
        pg_pct = (pg_placed / pg_grad * 100) if pg_grad > 0 else 0.0
        
        # Map JoSAA Name
        josaa_name = nirf_to_josaa.get(col['name'].strip().lower(), None)
        
        # Insert
        cursor.execute("""
            INSERT INTO nirf_placements_2025 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            col['id'], josaa_name, col['name'], col['rank'],
            ug_grad, ug_placed, ug_pct, ug_salary, ug_higher,
            pg_grad, pg_placed, pg_pct, pg_salary, pg_higher
        ))
        conn.commit()
        parsed_count += 1
        
    except Exception as e:
        print(f"  Error processing {col['name']}: {e}")
    finally:
        # Clean up temp file
        if os.path.exists(temp_pdf):
            try:
                os.remove(temp_pdf)
            except:
                pass

print(f"Successfully processed {parsed_count} PDFs and stored their placements.")
conn.close()
