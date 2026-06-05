import requests
import fitz
import re
import sqlite3

def clean_headers(txt):
    for kw in ['INSTITUTE NAME', 'STREAM', 'QUOTA', 'CATEGORY', 'SEAT TYPE', 'OPENING RANK', 'CLOSING RANK', 'OPENING', 'CLOSING', 'RANK', 'OJEE 2024']:
        txt = re.sub(r'(?i)\b' + re.escape(kw) + r'\b', '', txt)
    txt = re.sub(r'(?i)AND CLOSING RANK.*', '', txt)
    return re.sub(r'\s+', ' ', txt).strip()

def get_inst_type(name):
    name_lower = name.lower()
    gov_keywords = [
        'government', 'govt', 'outr', 'igit', 'vssut', 
        'veer surendra sai', 'parala maharaja', 'pmec',
        'c.t.e', 'cet', 'bput', 'cipet', 'ghani khan',
        'biju patnaik university', 'biju pattanaik film',
        'indira gandhi', 'odisha university of technology',
        'sambalpur university', 'plastic engineering'
    ]
    for kw in gov_keywords:
        if kw in name_lower:
            return 'Government'
    return 'Private Self-Financing'

def parse_ojee_page(page):
    words = page.get_text("words")
    if not words:
        return []
        
    lines = {}
    for w in words:
        y = round(w[1], 1)
        found = False
        for ly in lines:
            if abs(y - ly) <= 3:
                lines[ly].append(w)
                found = True
                break
        if not found:
            lines[y] = [w]
            
    sorted_ys = sorted(lines.keys())
    
    records = []
    current_inst_parts = []
    current_stream_parts = []
    
    for y in sorted_ys:
        line_words = sorted(lines[y], key=lambda w: w[0])
        
        col_inst = []
        col_stream = []
        col_quota = []
        col_cat = []
        col_gender = []
        col_open = []
        col_close = []
        
        for w in line_words:
            x = (w[0] + w[2]) / 2
            txt = w[4].strip()
            
            if x < 260:
                col_inst.append(txt)
            elif 270 <= x < 600:
                col_stream.append(txt)
            elif 600 <= x < 640:
                col_quota.append(txt)
            elif 645 <= x < 685:
                col_cat.append(txt)
            elif 690 <= x < 760:
                col_gender.append(txt)
            elif 765 <= x < 805:
                col_open.append(txt)
            elif 810 <= x < 850:
                col_close.append(txt)
                
        # Accumulate institute and stream lines
        if col_inst:
            current_inst_parts.append(" ".join(col_inst))
        if col_stream:
            current_stream_parts.append(" ".join(col_stream))
            
        # If we have ranks on this line, it's a data row
        if col_close and (col_open or col_cat):
            inst_name = clean_headers(" ".join(current_inst_parts))
            stream_name = clean_headers(" ".join(current_stream_parts))
            quota = " ".join(col_quota).strip()
            cat = " ".join(col_cat).strip()
            gender_raw = " ".join(col_gender).strip()
            op_rank_str = " ".join(col_open).strip()
            cl_rank_str = " ".join(col_close).strip()
            
            # Clean stream name (remove merged quota suffixes)
            # Remove any trailing junk like 'HS', 'ZZ', etc.
            stream_name = re.sub(r'\s+\(?HS\)?$', '', stream_name)
            stream_name = re.sub(r'\s+\(?ZZ\)?$', '', stream_name)
            stream_name = re.sub(r'\s+integHS$', '', stream_name)
            stream_name = re.sub(r'\s+\(?SSC\)?\s*-?\s*\(?HS\)?$', '', stream_name)
            stream_name = re.sub(r'\s+\(?SSC\)?\s*-?\s*\(?OL\)?$', '', stream_name)
            stream_name = stream_name.strip()
            
            # Quota cleanup
            quota_clean = quota
            if not quota_clean:
                # Deduce quota from stream name suffix if it was merged
                if 'integHS' in stream_name:
                    quota_clean = 'integHS'
                elif 'HS' in stream_name:
                    quota_clean = 'HS'
                elif 'ZZ' in stream_name:
                    quota_clean = 'ZZ'
            
            # Map domicile
            # HS, integHS, OL represent Odisha Home State Quotas.
            # ZZ, JEE MAIN represent Out of State / All India.
            quota_lower = quota_clean.lower()
            if 'zz' in quota_lower or 'main' in quota_lower:
                domicile = 'N'
            else:
                domicile = 'Y' # Default to Home State quota
                
            # Map gender
            gender = 'OP'
            if gender_raw == 'Female Only':
                gender = 'F'
            elif gender_raw == 'Gender Neutral':
                gender = 'OP'
                
            if inst_name and stream_name and cl_rank_str.isdigit():
                records.append({
                    'institute': inst_name,
                    'stream': stream_name,
                    'quota': quota_clean,
                    'category': cat,
                    'gender': gender,
                    'domicile': domicile,
                    'opening': int(op_rank_str) if op_rank_str.isdigit() else None,
                    'closing': int(cl_rank_str)
                })
                
            # Clear accumulators after processing the data row
            current_inst_parts = []
            current_stream_parts = []
            
    return records

def main():
    url = "https://cdnbbsr.s3waas.gov.in/s36832a7b24bc06775d02b7406880b93fc/uploads/2025/05/2025052291.pdf"
    print("Downloading OJEE PDF...")
    res = requests.get(url, timeout=30)
    res.raise_for_status()
    doc = fitz.open(stream=res.content, filetype='pdf')
    
    db_rows = []
    total_pages = len(doc)
    print(f"Total pages: {total_pages}")
    
    for idx, page in enumerate(doc):
        recs = parse_ojee_page(page)
        for r in recs:
            inst_type = get_inst_type(r['institute'])
            # Schema: state, round, institute_name, branch, category, class, gender, domicile, jk_residents, jk_migrants, opening_rank, closing_rank, institute_type
            db_rows.append((
                'OD',
                'Final Round',
                r['institute'],
                r['stream'],
                r['category'],
                'State Level',
                r['gender'],
                r['domicile'],
                'N',
                'N',
                r['opening'],
                r['closing'],
                inst_type
            ))
        if (idx + 1) % 10 == 0:
            print(f"Processed {idx + 1}/{total_pages} pages...")
            
    print(f"Parsed {len(db_rows)} total records.")
    
    # Save to database
    db_path = "josaa_data.db"
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    print("Deleting old OJEE (OD) records if any exist...")
    cursor.execute("DELETE FROM state_dte_cutoff_2026 WHERE state = 'OD'")
    conn.commit()
    
    print(f"Inserting {len(db_rows)} OJEE records into state_dte_cutoff_2026...")
    cursor.executemany("""
        INSERT INTO state_dte_cutoff_2026 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, db_rows)
    conn.commit()
    
    cursor.execute("SELECT count(*) FROM state_dte_cutoff_2026 WHERE state = 'OD'")
    count = cursor.fetchone()[0]
    print(f"Completed successfully! Total OD records in database: {count}")
    conn.close()

if __name__ == "__main__":
    main()
