import requests
import fitz
import sqlite3
import urllib3
import re
import os
import time

# Disable warnings for insecure requests
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

db_path = 'josaa_data.db'
urls = {
    'Round 1': 'https://cdnbbsr.s3waas.gov.in/s32eefd571ad72f6712a22e6f6636f0b4c/uploads/2025/07/2025070335.pdf',
    'Round 2': 'https://cdnbbsr.s3waas.gov.in/s32eefd571ad72f6712a22e6f6636f0b4c/uploads/2025/07/2025071642.pdf'
}

branch_keywords = [
    'computer', 'civil', 'mechanical', 'electrical', 'electronics', 'information', 
    'chemical', 'mining', 'metallurgical', 'agri', 'food', 'bio', 'industrial', 
    'production', 'plastic', 'textile', 'aeronautical', 'automobile', 'mechatronics', 
    'nanotechnology', 'robotics', 'artificial', 'data science', 'cyber', 'cloud', 'internet'
]

header_lines_set = {
    'institute name', 'program name', 'quota', 'alloted', 'category', 'subcategory', 
    'allotted', 'gender', 'state', 'opening', 'closing', 'rank', 'alloted category',
    'alloted subcategory', 'allotted gender', 'state opening rank', 'state closing rank',
    'opening rank', 'closing rank'
}

def clean_name(name):
    return re.sub(r'\s+', ' ', name).strip()

def is_header_or_footer(line):
    line_lower = line.lower().strip()
    if line_lower in header_lines_set:
        return True
    if re.search(r'round-\d+', line_lower):
        return True
    if re.search(r'page \d+ of \d+', line_lower):
        return True
    if re.search(r'or-cr session', line_lower):
        return True
    if line_lower.startswith('page') and any(char.isdigit() for char in line_lower):
        return True
    return False

def get_institute_type(name):
    name_lower = name.lower()
    if 'govt' in name_lower or 'government' in name_lower:
        return 'GOVERNMENT'
    elif 'university' in name_lower or 'csvtu' in name_lower:
        return 'UNIVERSITY OWNED'
    else:
        return 'PRIVATE'

def parse_pdf(pdf_path, round_name):
    doc = fitz.open(pdf_path)
    records = []
    
    for p_idx in range(len(doc)):
        page = doc[p_idx]
        lines = [line.strip() for line in page.get_text().split('\n') if line.strip()]
        
        # Filter out header/footer lines
        filtered_lines = [line for line in lines if not is_header_or_footer(line)]
            
        # Parse filtered lines
        idx = 0
        while idx < len(filtered_lines):
            suffix_found = False
            suffix_start = -1
            
            for i in range(idx + 2, len(filtered_lines) - 2):
                g = filtered_lines[i]
                op = filtered_lines[i+1]
                cl = filtered_lines[i+2]
                
                if g in ['Both', 'Female', 'Male'] and op.isdigit() and cl.isdigit():
                    if i >= 3:
                        q = filtered_lines[i-3]
                        if 'quota' in q.lower():
                            suffix_found = True
                            suffix_start = i - 3
                            break
                            
            if not suffix_found:
                break
                
            preceding = filtered_lines[idx:suffix_start]
            idx = suffix_start + 6
            
            if not preceding:
                continue
                
            inst_parts = []
            prog_parts = []
            in_prog = False
            
            for line in preceding:
                line_lower = line.lower()
                if not in_prog and any(line_lower.startswith(k) or line_lower.strip().startswith('(' + k) for k in branch_keywords):
                    in_prog = True
                
                if in_prog:
                    prog_parts.append(line)
                else:
                    inst_parts.append(line)
                    
            if not inst_parts or not prog_parts:
                if len(preceding) > 1:
                    inst_parts = preceding[:1]
                    prog_parts = preceding[1:]
                else:
                    inst_parts = preceding
                    prog_parts = ['Unknown']
                    
            inst_name = clean_name(" ".join(inst_parts))
            prog_name = clean_name(" ".join(prog_parts))
            
            quota = filtered_lines[suffix_start]
            category = filtered_lines[suffix_start+1]
            subcat = filtered_lines[suffix_start+2]
            gender = filtered_lines[suffix_start+3]
            op_rank = int(filtered_lines[suffix_start+4])
            cl_rank = int(filtered_lines[suffix_start+5])
            
            # Normalize quota to domicile: State Quota -> 'Y', All India Quota -> 'AI'
            domicile = 'Y'
            if 'all india' in quota.lower():
                domicile = 'AI'
                
            # Class mapping
            cls = subcat
            
            inst_type = get_institute_type(inst_name)
            
            records.append((
                round_name, inst_name, prog_name, category, cls, gender, domicile,
                'N', 'N', op_rank, cl_rank, inst_type
            ))
            
    return records

try:
    print("Connecting to database...")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Create table if not exists
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS state_dte_cutoff_2026 (
            state TEXT,
            round TEXT,
            institute_name TEXT,
            branch TEXT,
            category TEXT,
            class TEXT,
            gender TEXT,
            domicile TEXT,
            jk_residents TEXT,
            jk_migrants TEXT,
            opening_rank INTEGER,
            closing_rank INTEGER,
            institute_type TEXT
        )
    """)
    conn.commit()
    
    # Clear existing CG records
    cursor.execute("DELETE FROM state_dte_cutoff_2026 WHERE state = 'CG'")
    conn.commit()
    
    total_scraped = 0
    
    for rnd, url in urls.items():
        pdf_path = f"cg_cutoff_{rnd.replace(' ', '_').lower()}.pdf"
        
        # Download PDF if not exists
        if not os.path.exists(pdf_path):
            print(f"Downloading CG cutoff PDF for {rnd} from {url}...")
            res = requests.get(url, verify=False, timeout=60)
            res.raise_for_status()
            with open(pdf_path, 'wb') as f:
                f.write(res.content)
            print("  Download complete.")
            
        print(f"Parsing CG {rnd} cutoffs...")
        records = parse_pdf(pdf_path, rnd)
        print(f"  Parsed {len(records)} records.")
        
        # Insert records in batch
        if records:
            cursor.executemany("""
                INSERT INTO state_dte_cutoff_2026 VALUES ('CG', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, records)
            conn.commit()
            total_scraped += len(records)
            
    print(f"\nSuccessfully populated database. Scraped {total_scraped} CG records into table state_dte_cutoff_2026.")
    
except Exception as e:
    print("Error:", e)
finally:
    conn.close()
