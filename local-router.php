<?php
$path = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);
$decodedPath = rawurldecode($path ?: '/');
$normalizedPath = '/' . ltrim(str_replace('\\', '/', $decodedPath), '/');
$pathParts = explode('/', trim($normalizedPath, '/'));
if (strpos(strtolower($normalizedPath), '/sota_api/') === 0 || strtolower($normalizedPath) === '/sota_api'
    || in_array('..', $pathParts, true)
    || array_filter($pathParts, function ($part) { return $part !== '' && isset($part[0]) && $part[0] === '.'; })) {
    http_response_code(404);
    exit;
}
$file = __DIR__ . $path;

if (is_dir($file) && (is_file(rtrim($file, '/\\') . '/index.php') || is_file(rtrim($file, '/\\') . '/index.html'))) {
    return false;
}

if ($path !== '/' && is_file($file)) {
    return false;
}

require __DIR__ . '/index.php';
