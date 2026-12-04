<?php
// evtheskater poll, running on SiteGround next to the website.
//
//   GET  /api/poll?id=next-video                              -> { id, counts: { option: n }, total, voted: option | null }
//   POST /api/vote  {"poll": "next-video", "option": "lake"}   -> same shape, after recording the vote
//
// (.htaccess in this folder maps /api/poll and /api/vote to this file.)
//
// One vote per person per poll. A person is a salted SHA-256 of their IP address: the address itself is never stored.
// The votes (SQLite) and the salt live in poll-data/, next to public_html, where the web can't reach them. Both are
// created on the first request.

declare(strict_types=1);

// Polls and the options each one accepts. The question and the option labels are in index.html (id="poll").
const POLLS = [
    'next-video' => ['lake', 'tutorial', 'levels', 'challenge', 'rink'],
];

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store, private, max-age=0');
header('X-Content-Type-Options: nosniff');

function send(array $body, int $status = 200): void
{
    http_response_code($status);
    echo json_encode($body);
    exit;
}

// public_html/api/poll.php -> the folder that holds public_html. POLL_DATA overrides it for testing.
function dataDir(): string
{
    $dir = getenv('POLL_DATA') ?: dirname(__DIR__, 2) . '/poll-data';
    if (!is_dir($dir) && !@mkdir($dir, 0700, true) && !is_dir($dir)) {
        send(['error' => 'storage unavailable'], 500);
    }
    return $dir;
}

function salt(string $dir): string
{
    $file = $dir . '/salt';
    $fh = @fopen($file, 'x');            // only the first request ever creates it
    if ($fh !== false) {
        fwrite($fh, bin2hex(random_bytes(32)));
        fclose($fh);
        @chmod($file, 0600);
    }
    $salt = trim((string) @file_get_contents($file));
    if (strlen($salt) < 32) {
        send(['error' => 'salt unavailable'], 500);
    }
    return $salt;
}

function db(string $dir): PDO
{
    $db = new PDO('sqlite:' . $dir . '/votes.sqlite', null, null, [
        PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_TIMEOUT => 5,
    ]);
    $db->exec('CREATE TABLE IF NOT EXISTS votes (
        poll   TEXT    NOT NULL,
        voter  TEXT    NOT NULL,
        option TEXT    NOT NULL,
        at     INTEGER NOT NULL,
        PRIMARY KEY (poll, voter)
    )');
    return $db;
}

function results(PDO $db, string $poll, string $voter): array
{
    $counts = array_fill_keys(POLLS[$poll], 0);
    $q = $db->prepare('SELECT option, COUNT(*) AS n FROM votes WHERE poll = ? GROUP BY option');
    $q->execute([$poll]);
    foreach ($q->fetchAll(PDO::FETCH_ASSOC) as $row) {
        if (array_key_exists($row['option'], $counts)) {
            $counts[$row['option']] = (int) $row['n'];
        }
    }
    $q = $db->prepare('SELECT option FROM votes WHERE poll = ? AND voter = ?');
    $q->execute([$poll, $voter]);
    $mine = $q->fetchColumn();
    return ['id' => $poll, 'counts' => $counts, 'total' => array_sum($counts), 'voted' => $mine === false ? null : $mine];
}

$action = $_GET['action'] ?? '';
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

try {
    if ($action === 'poll' && $method === 'GET') {
        $poll = (string) ($_GET['id'] ?? '');
        if (!isset(POLLS[$poll])) {
            send(['error' => 'unknown poll'], 404);
        }
    } elseif ($action === 'vote' && $method === 'POST') {
        // JSON only: a plain form on another site can't send this content type, so it can't vote for a visitor
        if (stripos($_SERVER['CONTENT_TYPE'] ?? '', 'application/json') !== 0) {
            send(['error' => 'bad request'], 400);
        }
        $body = json_decode((string) file_get_contents('php://input', false, null, 0, 2048), true);
        if (!is_array($body)) {
            send(['error' => 'bad request'], 400);
        }
        $poll = is_string($body['poll'] ?? null) ? $body['poll'] : '';
        $option = is_string($body['option'] ?? null) ? $body['option'] : '';
        if (!isset(POLLS[$poll])) {
            send(['error' => 'unknown poll'], 404);
        }
        if (!in_array($option, POLLS[$poll], true)) {
            send(['error' => 'unknown option'], 400);
        }
    } else {
        send(['error' => 'not found'], 404);
    }

    $dir = dataDir();
    $voter = hash('sha256', salt($dir) . '|' . $poll . '|' . ($_SERVER['REMOTE_ADDR'] ?? '0.0.0.0'));
    $db = db($dir);
    if ($action === 'vote') {
        // INSERT OR IGNORE: a second vote from the same person changes nothing
        $db->prepare('INSERT OR IGNORE INTO votes (poll, voter, option, at) VALUES (?, ?, ?, ?)')
           ->execute([$poll, $voter, $option, (int) round(microtime(true) * 1000)]);
    }
    send(results($db, $poll, $voter));
} catch (Throwable $e) {
    error_log('evtheskater poll: ' . $e->getMessage());
    send(['error' => 'server error'], 500);
}
