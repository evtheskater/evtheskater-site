<?php
// YouTube backup count. A SiteGround cron job runs it every 15 minutes:
//     php /home/customer/www/evtheskater.com/public_html/api/youtube-count.php
// (add -v to print what it wrote).
//
// It asks YouTube's official Data API for the channel's subscriber count and writes it to youtube-count.json in
// public_html. YouTube rounds that number down to three digits (549,000), so the page only uses it when it's above
// the exact Studio count in counts.json, which happens when the computer that reads Studio has been off a while.
//
// The API key is read from youtube-api-key.txt in the folder that holds public_html: never in public_html, never in
// git. Without it the script does nothing.

declare(strict_types=1);

if (PHP_SAPI !== 'cli') {                       // never from the web (api/.htaccess blocks it as well)
    http_response_code(404);
    exit;
}

const CHANNEL = 'UCFZ7tUfV-BXWeS7BLTthi_A';       // youtube.com/@evtheskater

$verbose = in_array('-v', $argv, true);
$public = dirname(__DIR__);                      // public_html
$keyFile = dirname($public) . '/youtube-api-key.txt';
$out = $public . '/youtube-count.json';

function fail(string $why): void
{
    fwrite(STDERR, gmdate('Y-m-d H:i') . " youtube-count: $why\n");
    exit(1);
}

$key = is_file($keyFile) ? trim((string) file_get_contents($keyFile)) : '';
if ($key === '') {
    fail("no API key in $keyFile");
}

$ch = curl_init('https://www.googleapis.com/youtube/v3/channels?part=statistics&id=' . CHANNEL . '&key=' . rawurlencode($key));
curl_setopt_array($ch, [CURLOPT_RETURNTRANSFER => true, CURLOPT_CONNECTTIMEOUT => 10, CURLOPT_TIMEOUT => 20]);
$body = curl_exec($ch);
$status = (int) curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
$answer = is_string($body) ? json_decode($body, true) : null;
if ($status !== 200) {
    // Google's own error message (for example "API key not valid"); it never contains the key
    fail("YouTube answered $status: " . ($answer['error']['message'] ?? ($body === false ? curl_error($ch) : 'no message')));
}

$stats = $answer['items'][0]['statistics'] ?? null;
$count = is_array($stats) ? (string) ($stats['subscriberCount'] ?? '') : '';
if (!empty($stats['hiddenSubscriberCount']) || !ctype_digit($count) || (int) $count <= 0) {
    fail('no subscriber count in the answer');
}

$json = json_encode(['updated' => gmdate('Y-m-d\TH:i:s\Z'), 'youtube' => (int) $count, 'rounded' => true]) . "\n";
$tmp = $out . '.tmp';                            // write, then swap in, so a visitor never reads half a file
if (file_put_contents($tmp, $json) === false || !chmod($tmp, 0644) || !rename($tmp, $out)) {
    fail("couldn't write $out");
}
if ($verbose) {
    echo "wrote $out: $json";
}
