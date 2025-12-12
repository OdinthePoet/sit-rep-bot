import yaml
from pathlib import Path


# Simple allow/deny lists - extend as needed
DEFAULT_POLICY = {
'allow': ['reuters.com','bbc.co.uk','apnews.com','nytimes.com','washingtonpost.com'],
'deny': ['exampletabloid.com','clickbait.example'],
'flag_state_media': ['rt.com','tass.com']
}


def load_policy(path: Path = None):
if path and path.exists():
with open(path,'r',encoding='utf-8') as f:
return yaml.safe_load(f)
return DEFAULT_POLICY


def domain_from_url(url: str) -> str:
try:
from urllib.parse import urlparse
host = urlparse(url).netloc.lower()
# strip subdomains
parts = host.split('.')
if len(parts) >= 2:
return '.'.join(parts[-2:])
return host
except Exception:
return ''


def is_allowed(url: str, policy=None):
if not url:
return False
if policy is None:
policy = DEFAUL