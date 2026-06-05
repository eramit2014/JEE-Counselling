<?php
$_GET = [
    'action' => 'mp_dte_cutoff',
    'search' => 'Shri G.S. Institute',
    'category' => 'UR'
];

ob_start();
include 'api.php';
$output = ob_get_clean();

$data = json_decode($output, true);
echo "Status: " . $data['status'] . "\n";
echo "Count: " . $data['count'] . "\n";
echo "First 2 records:\n";
print_r(array_slice($data['data'], 0, 2));

echo "\nFilter options:\n";
echo "Categories: " . implode(', ', $data['categories']) . "\n";
echo "Domiciles: " . implode(', ', $data['domiciles']) . "\n";
echo "Types: " . implode(', ', $data['types']) . "\n";
echo "Classes: " . implode(', ', $data['classes']) . "\n";
?>
