<?php
header('Content-Type: application/json');
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: GET, POST');
header("Access-Control-Allow-Headers: X-Requested-With");
header('Cache-Control: no-store, no-cache, must-revalidate, max-age=0');
header('Cache-Control: post-check=0, pre-check=0', false);
header('Pragma: no-cache');

try {
    $db = new PDO('sqlite:' . __DIR__ . '/josaa_data.db');
    $db->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);

    // 1. NIRF List Action
    if (isset($_GET['action']) && $_GET['action'] === 'nirf') {
        $search = isset($_GET['search']) ? $_GET['search'] : '';
        $state = isset($_GET['state']) ? $_GET['state'] : 'ALL';
        
        $query = 'SELECT n.rank, n.name, n.city, n.state, n.score, p.ug_placement_pct, p.ug_median_salary, p.pg_placement_pct, p.pg_median_salary FROM nirf_2025 n LEFT JOIN nirf_placements_2025 p ON n.name = p.nirf_name';
        $conditions = [];
        $params = [];
        
        if (!empty($search)) {
            $conditions[] = '(n.name LIKE :search OR n.city LIKE :search)';
            $params[':search'] = '%' . $search . '%';
        }
        
        if ($state !== 'ALL') {
            $conditions[] = 'n.state = :state';
            $params[':state'] = $state;
        }
        
        if (count($conditions) > 0) {
            $query .= ' WHERE ' . implode(' AND ', $conditions);
        }
        
        // Sorting: Rank is text ("1", "101-150"). Sorting by score DESC, then cast(rank as integer) ASC
        $query .= ' ORDER BY CASE WHEN n.score IS NOT NULL THEN 0 ELSE 1 END, n.score DESC, CAST(n.rank AS INTEGER) ASC, n.rank ASC';
        
        $stmt = $db->prepare($query);
        $stmt->execute($params);
        $results = $stmt->fetchAll(PDO::FETCH_ASSOC);
        
        // Get list of unique states for the filter
        $stateStmt = $db->query('SELECT DISTINCT state FROM nirf_2025 WHERE state IS NOT NULL ORDER BY state ASC');
        $states = $stateStmt->fetchAll(PDO::FETCH_COLUMN);
        
        echo json_encode([
            'status' => 'success',
            'count' => count($results),
            'states' => $states,
            'data' => $results
        ]);
        exit;
    }

    // 1.5 Seat Matrix Action
    if (isset($_GET['action']) && $_GET['action'] === 'seat_matrix') {
        $instType = isset($_GET['inst_type']) ? $_GET['inst_type'] : 'ALL';
        $institute = isset($_GET['institute']) ? $_GET['institute'] : '';
        $program = isset($_GET['program']) ? $_GET['program'] : '';
        
        $query = 'SELECT s.*, m.nirf_rank as NirfRank 
                  FROM josaa_seat_matrix s
                  LEFT JOIN institute_nirf_map m ON s.institute = m.josaa_name';
        $conditions = [];
        $params = [];
        
        if ($instType !== 'ALL') {
            if ($instType === 'IIT') {
                $conditions[] = '(s.institute LIKE "Indian Institute of Technology%" OR s.institute LIKE "Indian Institute  of Technology%")';
            } elseif ($instType === 'NIT') {
                $conditions[] = '(s.institute LIKE "National Institute of Technology%" OR s.institute LIKE "Malaviya National%" OR s.institute LIKE "Motilal Nehru National%" OR s.institute LIKE "Maulana Azad National%" OR s.institute LIKE "Dr B R Ambedkar National%" OR s.institute LIKE "Sardar Vallabhbhai National%" OR s.institute LIKE "Visvesvaraya National%" OR s.institute LIKE "Indian Institute of Engineering Science and Technology%")';
            } elseif ($instType === '3IT') {
                $conditions[] = '(s.institute LIKE "Indian Institute of Information Technology%" OR s.institute LIKE "Pt. Dwarka%" OR s.institute LIKE "Atal Bihari Vajpayee%" OR s.institute LIKE "INDIAN INSTITUTE OF INFORMATION TECHNOLOGY%")';
            } elseif ($instType === 'CFI') {
                $conditions[] = 's.institute NOT LIKE "Indian Institute of Technology%" 
                                 AND s.institute NOT LIKE "Indian Institute  of Technology%"
                                 AND s.institute NOT LIKE "National Institute of Technology%" 
                                 AND s.institute NOT LIKE "Malaviya National%" 
                                 AND s.institute NOT LIKE "Motilal Nehru National%" 
                                 AND s.institute NOT LIKE "Maulana Azad National%" 
                                 AND s.institute NOT LIKE "Dr B R Ambedkar National%" 
                                 AND s.institute NOT LIKE "Sardar Vallabhbhai National%" 
                                 AND s.institute NOT LIKE "Visvesvaraya National%" 
                                 AND s.institute NOT LIKE "Indian Institute of Information Technology%" 
                                 AND s.institute NOT LIKE "Pt. Dwarka%" 
                                 AND s.institute NOT LIKE "Atal Bihari Vajpayee%"
                                 AND s.institute NOT LIKE "INDIAN INSTITUTE OF INFORMATION TECHNOLOGY%"';
            }
        }
        
        if (!empty($institute)) {
            $conditions[] = 's.institute LIKE :institute';
            $params[':institute'] = '%' . $institute . '%';
        }
        
        if (!empty($program)) {
            $conditions[] = 's.program LIKE :program';
            $params[':program'] = '%' . $program . '%';
        }
        
        if (count($conditions) > 0) {
            $query .= ' WHERE ' . implode(' AND ', $conditions);
        }
        
        $query .= ' ORDER BY s.institute ASC, s.program ASC';
        
        $stmt = $db->prepare($query);
        $stmt->execute($params);
        $results = $stmt->fetchAll(PDO::FETCH_ASSOC);
        
        echo json_encode([
            'status' => 'success',
            'count' => count($results),
            'data' => $results
        ]);
        exit;
    }

    // 1.7 MP State Counselling Intake Action (DTE)
    if (isset($_GET['action']) && $_GET['action'] === 'mp_dte') {
        $search = isset($_GET['search']) ? $_GET['search'] : '';
        $district = isset($_GET['district']) ? $_GET['district'] : 'ALL';
        $type = isset($_GET['type']) ? $_GET['type'] : 'ALL';
        $univ = isset($_GET['university']) ? $_GET['university'] : 'ALL';
        
        $query = 'SELECT college_id, institute_name, branch, total_intake, tfw_seats, ips_seats, nri_seats, ews_seats, pio_fn_seats, ntpc_seats, institute_type, aicte_code, remark, fee_status, minority_status, university, district 
                  FROM mp_dte_intake_2026';
        
        $conditions = [];
        $params = [];
        
        if (!empty($search)) {
            $conditions[] = '(institute_name LIKE :search OR branch LIKE :search OR college_id LIKE :search)';
            $params[':search'] = '%' . $search . '%';
        }
        
        if ($district !== 'ALL') {
            $conditions[] = 'district = :district';
            $params[':district'] = $district;
        }
        
        if ($type !== 'ALL') {
            $conditions[] = 'institute_type = :type';
            $params[':type'] = $type;
        }
        
        if ($univ !== 'ALL') {
            $conditions[] = 'university = :univ';
            $params[':univ'] = $univ;
        }
        
        if (count($conditions) > 0) {
            $query .= ' WHERE ' . implode(' AND ', $conditions);
        }
        
        $query .= ' ORDER BY institute_name ASC, branch ASC';
        
        $stmt = $db->prepare($query);
        $stmt->execute($params);
        $results = $stmt->fetchAll(PDO::FETCH_ASSOC);
        
        // Fetch unique filter values for the dropdowns
        $districtsStmt = $db->query('SELECT DISTINCT district FROM mp_dte_intake_2026 WHERE district IS NOT NULL ORDER BY district ASC');
        $districts = $districtsStmt->fetchAll(PDO::FETCH_COLUMN);
        
        $typesStmt = $db->query('SELECT DISTINCT institute_type FROM mp_dte_intake_2026 WHERE institute_type IS NOT NULL ORDER BY institute_type ASC');
        $types = $typesStmt->fetchAll(PDO::FETCH_COLUMN);
        
        $univStmt = $db->query('SELECT DISTINCT university FROM mp_dte_intake_2026 WHERE university IS NOT NULL ORDER BY university ASC');
        $univs = $univStmt->fetchAll(PDO::FETCH_COLUMN);
        
        echo json_encode([
            'status' => 'success',
            'count' => count($results),
            'districts' => $districts,
            'types' => $types,
            'universities' => $univs,
            'data' => $results
        ]);
        exit;
    }

    // 1.8 State Counselling Cutoff Action (DTE) - MP & CG
    if (isset($_GET['action']) && $_GET['action'] === 'mp_dte_cutoff') {
        $state = isset($_GET['state']) ? $_GET['state'] : 'MP';
        $round = isset($_GET['round']) ? $_GET['round'] : 'ALL';
        $search = isset($_GET['search']) ? $_GET['search'] : '';
        $category = isset($_GET['category']) ? $_GET['category'] : 'ALL';
        $domicile = isset($_GET['domicile']) ? $_GET['domicile'] : 'ALL';
        $type = isset($_GET['type']) ? $_GET['type'] : 'ALL';
        $class = isset($_GET['class']) ? $_GET['class'] : 'ALL';
        
        $query = 'SELECT institute_name, branch, category, class, gender, domicile as mp_domicile, jk_residents, jk_migrants, opening_rank, closing_rank, institute_type, round 
                  FROM state_dte_cutoff_2026';
                  
        $conditions = ['state = :state'];
        $params = [':state' => $state];
        
        if ($round !== 'ALL') {
            $conditions[] = 'round = :round';
            $params[':round'] = $round;
        }
        
        if (!empty($search)) {
            $conditions[] = '(institute_name LIKE :search OR branch LIKE :search)';
            $params[':search'] = '%' . $search . '%';
        }
        
        if ($category !== 'ALL') {
            $conditions[] = 'category = :category';
            $params[':category'] = $category;
        }
        
        if ($domicile !== 'ALL') {
            $conditions[] = 'domicile = :domicile';
            $params[':domicile'] = $domicile;
        }
        
        if ($type !== 'ALL') {
            $conditions[] = 'institute_type = :type';
            $params[':type'] = $type;
        }
        
        if ($class !== 'ALL') {
            $conditions[] = 'class = :class';
            $params[':class'] = $class;
        }
        
        if (count($conditions) > 0) {
            $query .= ' WHERE ' . implode(' AND ', $conditions);
        }
        
        $query .= ' ORDER BY institute_name ASC, branch ASC, closing_rank ASC';
        
        $stmt = $db->prepare($query);
        $stmt->execute($params);
        $results = $stmt->fetchAll(PDO::FETCH_ASSOC);
        
        // Fetch unique values for dropdowns, filtered by selected state
        $catsStmt = $db->prepare('SELECT DISTINCT category FROM state_dte_cutoff_2026 WHERE state = :state AND category IS NOT NULL ORDER BY category ASC');
        $catsStmt->execute([':state' => $state]);
        $categories = $catsStmt->fetchAll(PDO::FETCH_COLUMN);
        
        $domsStmt = $db->prepare('SELECT DISTINCT domicile FROM state_dte_cutoff_2026 WHERE state = :state AND domicile IS NOT NULL ORDER BY domicile ASC');
        $domsStmt->execute([':state' => $state]);
        $domiciles = $domsStmt->fetchAll(PDO::FETCH_COLUMN);
        
        $typesStmt = $db->prepare('SELECT DISTINCT institute_type FROM state_dte_cutoff_2026 WHERE state = :state AND institute_type IS NOT NULL ORDER BY institute_type ASC');
        $typesStmt->execute([':state' => $state]);
        $types = $typesStmt->fetchAll(PDO::FETCH_COLUMN);
        
        $classesStmt = $db->prepare('SELECT DISTINCT class FROM state_dte_cutoff_2026 WHERE state = :state AND class IS NOT NULL ORDER BY class ASC');
        $classesStmt->execute([':state' => $state]);
        $classes = $classesStmt->fetchAll(PDO::FETCH_COLUMN);
        
        $roundsStmt = $db->prepare('SELECT DISTINCT round FROM state_dte_cutoff_2026 WHERE state = :state AND round IS NOT NULL ORDER BY round ASC');
        $roundsStmt->execute([':state' => $state]);
        $rounds = $roundsStmt->fetchAll(PDO::FETCH_COLUMN);
        
        echo json_encode([
            'status' => 'success',
            'count' => count($results),
            'categories' => $categories,
            'domiciles' => $domiciles,
            'types' => $types,
            'classes' => $classes,
            'rounds' => $rounds,
            'data' => $results
        ]);
        exit;
    }

    // 2. Default Prediction Action
    $rank = isset($_GET['rank']) ? (int)$_GET['rank'] : 0;
    $category = isset($_GET['category']) ? $_GET['category'] : 'OPEN';
    $year = isset($_GET['year']) ? (int)$_GET['year'] : 2025;
    $round = isset($_GET['round']) ? (int)$_GET['round'] : 6;
    $gender = isset($_GET['gender']) ? $_GET['gender'] : 'ALL';
    
    // We want colleges where Closing Rank >= user rank
    $query = 'SELECT s.Institute, s."Academic Program Name" as Program, s.Quota, s."Seat Type" as Category, s.Gender, s."Opening Rank" as OpeningRank, s."Closing Rank" as ClosingRank, s.Year, s.Round, m.nirf_rank as NirfRank, m.nirf_score as NirfScore, p.ug_placement_pct, p.ug_median_salary, p.pg_placement_pct, p.pg_median_salary
              FROM seat_matrix s
              LEFT JOIN institute_nirf_map m ON s.Institute = m.josaa_name
              LEFT JOIN nirf_placements_2025 p ON s.Institute = p.josaa_name
              WHERE s."Seat Type" = :category 
                AND s."Closing Rank" >= :rank
                AND s.Year = :year
                AND s.Round = :round';
                
    if ($gender !== 'ALL') {
        if ($gender === 'Gender-Neutral') {
            $query .= ' AND (s.Gender = :gender OR s.Gender IS NULL)';
        } else {
            $query .= ' AND s.Gender = :gender';
        }
    }
    
    $query .= ' ORDER BY s."Closing Rank" ASC LIMIT 500';
              
    $stmt = $db->prepare($query);
    
    $params = [
        ':category' => $category,
        ':rank' => $rank,
        ':year' => $year,
        ':round' => $round
    ];
    if ($gender !== 'ALL') {
        $params[':gender'] = $gender;
    }
    
    $stmt->execute($params);
    
    $results = $stmt->fetchAll(PDO::FETCH_ASSOC);
    
    echo json_encode([
        'status' => 'success',
        'count' => count($results),
        'data' => $results
    ]);

} catch (Exception $e) {
    echo json_encode([
        'status' => 'error',
        'message' => $e->getMessage()
    ]);
}
?>
