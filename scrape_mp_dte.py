import urllib.request
import urllib.parse
from bs4 import BeautifulSoup
import ssl
import http.cookiejar
import sqlite3
import time

db_path = 'josaa_data.db'
url = "https://dte.mponline.gov.in/Portal/Services/OnlineCounselling/Administration/InitialIntake.aspx?tryearfil=qAuEt87275kBgN8sUqymXA%3d%3d"

# Set up database connection
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Drop existing table if exists
cursor.execute("DROP TABLE IF EXISTS mp_dte_intake_2026")
cursor.execute("""
    CREATE TABLE mp_dte_intake_2026 (
        college_id TEXT,
        institute_name TEXT,
        branch TEXT,
        total_intake INTEGER,
        tfw_seats INTEGER,
        ips_seats INTEGER,
        nri_seats INTEGER,
        ews_seats TEXT,
        pio_fn_seats INTEGER,
        ntpc_seats INTEGER,
        institute_type TEXT,
        aicte_code TEXT,
        remark TEXT,
        fee_status TEXT,
        minority_status TEXT,
        university TEXT,
        district TEXT
    )
""")
conn.commit()

# Set up session & cookies
cj = http.cookiejar.CookieJar()
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj), urllib.request.HTTPSHandler(context=ctx))
urllib.request.install_opener(opener)

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
    'Connection': 'keep-alive',
}

try:
    print("1. Performing GET request to DTE portal to fetch viewstate and districts list...")
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req) as response:
        html = response.read()
    
    soup = BeautifulSoup(html, 'html.parser')
    
    # Extract VIEWSTATE
    vs_el = soup.find('input', {'id': '__VIEWSTATE'})
    vsg_el = soup.find('input', {'id': '__VIEWSTATEGENERATOR'})
    
    viewstate = vs_el.get('value') if vs_el else ''
    viewstate_gen = vsg_el.get('value') if vsg_el else '8370EE9B'
    
    # Extract districts list
    city_select = soup.find('select', {'id': 'drpCity'})
    cities = []
    if city_select:
        for opt in city_select.find_all('option'):
            val = opt.get('value')
            text = opt.text.strip()
            if val != '0': # Skip 'All' since we want specific district tags
                cities.append((val, text))
                
    print(f"Found {len(cities)} districts to scrape.")
    
    scraped_rows_count = 0
    
    # Loop over cities
    for idx, (city_val, city_name) in enumerate(cities):
        print(f"[{idx+1}/{len(cities)}] Fetching B.Tech colleges in district {city_name} (Code: {city_val})...")
        
        # Prepare POST data
        data = {
            '__VIEWSTATE': viewstate,
            '__VIEWSTATEGENERATOR': viewstate_gen,
            '__VIEWSTATEENCRYPTED': '',
            'DrpYear': '2026',
            'ddlCourse': 'BE',
            'drpbranch': '00',
            'drpCity': city_val,
            'DrpInstType': '00',
            'drpSeatType': '0',
            'btnView': 'View'
        }
        
        headers_post = headers.copy()
        headers_post['Content-Type'] = 'application/x-www-form-urlencoded'
        headers_post['Origin'] = 'https://dte.mponline.gov.in'
        headers_post['Referer'] = url
        
        req_data = urllib.parse.urlencode(data).encode('utf-8')
        req = urllib.request.Request(url, data=req_data, headers=headers_post)
        
        try:
            with urllib.request.urlopen(req) as response:
                post_html = response.read()
            
            soup_post = BeautifulSoup(post_html, 'html.parser')
            
            # Update viewstate from response (sometimes ASP.NET changes viewstate between page transitions)
            vs_post = soup_post.find('input', {'id': '__VIEWSTATE'})
            if vs_post:
                viewstate = vs_post.get('value')
                
            table = soup_post.find('table', {'id': 'grdCollege'})
            if not table:
                # print(f"  No colleges found in {city_name}.")
                continue
                
            rows = table.find_all('tr', recursive=False)
            if not rows:
                tbody = table.find('tbody')
                if tbody:
                    rows = tbody.find_all('tr', recursive=False)
                    
            # Skip header row
            if len(rows) <= 1:
                continue
                
            district_insert_count = 0
            
            for r in rows[1:]:
                cols = r.find_all('td', recursive=False)
                if len(cols) >= 17:
                    # Clean and parse text
                    cid = cols[1].text.strip()
                    cname = cols[2].text.strip()
                    branch = cols[3].text.strip()
                    
                    intake = int(cols[4].text.strip()) if cols[4].text.strip().isdigit() else 0
                    tfw = int(cols[5].text.strip()) if cols[5].text.strip().isdigit() else 0
                    ips = int(cols[6].text.strip()) if cols[6].text.strip().isdigit() else 0
                    nri = int(cols[7].text.strip()) if cols[7].text.strip().isdigit() else 0
                    
                    ews = cols[8].text.strip()
                    
                    pio_fn = int(cols[9].text.strip()) if cols[9].text.strip().isdigit() else 0
                    ntpc = int(cols[10].text.strip()) if cols[10].text.strip().isdigit() else 0
                    
                    itype = cols[11].text.strip()
                    aicte = cols[12].text.strip()
                    remark = cols[13].text.strip()
                    fee = cols[14].text.strip()
                    minority = cols[15].text.strip()
                    univ = cols[16].text.strip()
                    
                    cursor.execute("""
                        INSERT INTO mp_dte_intake_2026 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (cid, cname, branch, intake, tfw, ips, nri, ews, pio_fn, ntpc, itype, aicte, remark, fee, minority, univ, city_name))
                    district_insert_count += 1
                    scraped_rows_count += 1
                    
            conn.commit()
            print(f"  Scraped {district_insert_count} college branches.")
            
        except Exception as e_city:
            print(f"  Error scraping city {city_name}: {e_city}")
            
        time.sleep(0.2) # Soft delay
        
    print(f"Successfully scraped {scraped_rows_count} entries into mp_dte_intake_2026 database.")
    
except Exception as e:
    print("General Scraper Error:", e)
finally:
    conn.close()
