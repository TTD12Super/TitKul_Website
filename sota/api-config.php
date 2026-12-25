<?php

function sota_api_base_url(): string
{
	$configured = trim((string)getenv('SOTA_API_BASE_URL'));
	if ($configured !== '') {
		$parts = parse_url($configured);
		if (!$parts || !in_array(strtolower($parts['scheme'] ?? ''), ['http', 'https'], true) || empty($parts['host']) || isset($parts['user']) || isset($parts['pass']) || isset($parts['query']) || isset($parts['fragment'])) {
			throw new RuntimeException('SOTA_API_BASE_URL không hợp lệ');
		}
		$page_host = strtolower((string)($_SERVER['HTTP_HOST'] ?? ''));
		$api_host = strtolower((string)$parts['host']);
		if (
			preg_match('/^(localhost|127\.0\.0\.1)(:\\d+)?$/', $page_host, $local_match)
			&& in_array($api_host, ['localhost', '127.0.0.1'], true)
		) {
			$port = isset($parts['port']) ? ':' . $parts['port'] : '';
			$path = $parts['path'] ?? '';
			$configured = strtolower($parts['scheme']) . '://' . $local_match[1] . $port . $path;
		}
		return rtrim($configured, '/');
	}

	$host = strtolower((string)($_SERVER['HTTP_HOST'] ?? ''));
	if (preg_match('/^localhost(:\d+)?$/', $host)) {
		return 'http://localhost:8101';
	}
	if (preg_match('/^127\.0\.0\.1(:\d+)?$/', $host)) {
		return 'http://127.0.0.1:8101';
	}
	return '';
}
