"""Public paper links only. No cookies, browser automation or background fetches."""
import re
import subprocess
import time
from urllib.parse import urlsplit
import platform_io

from sources import UserError

MAX_BYTES = 100 * 1024 * 1024
ALLOWED = {'openreview.net', 'api2.openreview.net', 'openaccess.thecvf.com',
           'arxiv.org', 'proceedings.neurips.cc', 'papers.nips.cc', 'proceedings.mlr.press'}


class NeedsPDF(UserError):
    """The reader can resume this action with a user-selected local file."""


def trusted(url):
    if not url or re.search(r'[\x00-\x20\\]', url):
        return False
    try:
        parts = urlsplit(url)
        return parts.scheme == 'https' and parts.hostname in ALLOWED and parts.netloc == parts.hostname
    except ValueError:
        return False


def pdf_link(p):
    """Recover direct links from a known paper ID, never from a title search."""
    link = p.get('pdf', '')
    if trusted(link):
        return link
    for url in (p.get('original'), p.get('url')):
        if not trusted(url):
            continue
        if re.fullmatch(r'https://openreview\.net/forum\?id=[\w-]+', url):
            return url.replace('/forum?', '/pdf?')
        if re.fullmatch(r'https://arxiv\.org/abs/[\d.]+(?:v\d+)?', url):
            return url.replace('/abs/', '/pdf/')
        if re.fullmatch(r'https://openaccess\.thecvf\.com/content[/_][^/]+/html/[^/]+\.html', url):
            return url.replace('/html/', '/papers/')[:-5] + '.pdf'
        if re.fullmatch(r'https://(?:proceedings\.neurips\.cc|papers\.nips\.cc)/paper(?:_files/paper)?/\d{4}/hash/[\w-]+-Abstract[^/]*\.html', url):
            return url.replace('/hash/', '/file/').replace('-Abstract', '-Paper')[:-5] + '.pdf'
    return ''


def fetch_pdf(url, dest):
    if not trusted(url):
        raise NeedsPDF('暂时没有可用的 PDF 直链')
    # Follow each redirect explicitly, including relative redirects resolved by curl.
    # Do not retry access challenges or use third-party mirrors.
    deadline = time.monotonic() + 65
    retry = True
    for _ in range(6):
        if not trusted(url):
            raise NeedsPDF('来源跳转到了其他网站')
        remaining = int(deadline - time.monotonic())
        if remaining < 1:
            raise NeedsPDF('下载超时')
        dest.unlink(missing_ok=True)
        try:
            response = subprocess.run([
                platform_io.curl_path(), '-q', '--globoff', '-sS', '--proto', '=https',
                '--max-filesize', str(MAX_BYTES), '--connect-timeout', '8',
                '--max-time', str(remaining), '-A', platform_io.user_agent('2.3'),
                '-H', 'Accept: application/pdf, application/octet-stream;q=0.9, */*;q=0.5',
                '-o', str(dest), '-w', '%{http_code}\n%{redirect_url}', '--', url
            ], capture_output=True, timeout=remaining + 2,
               creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except subprocess.TimeoutExpired:
            raise NeedsPDF('下载超时')
        except OSError as exc:
            raise NeedsPDF('无法启动系统 curl，请在浏览器中下载。') from exc
        status, _, location = response.stdout.decode('utf-8', 'replace').replace('\r\n','\n').strip().partition('\n')
        if response.returncode == 63:
            raise NeedsPDF('文件超过 100 MB')
        if status in ('401', '403', '429') or (location and '/challenge' in location):
            raise NeedsPDF('来源限制自动下载，请用浏览器获取原文')
        if retry and (response.returncode in (6, 7, 18, 52, 55, 56) or status in ('502', '503', '504')):
            retry = False
            time.sleep(0.6)
            continue
        if response.returncode:
            raise NeedsPDF('下载超时' if response.returncode == 28 else '网络连接中断')
        if status in ('301', '302', '303', '307', '308') and location:
            url = location
            continue
        if status == '200':
            return
        if status == '404' and re.fullmatch(r'https://openreview\.net/pdf\?id=[\w-]+', url):
            url = url.replace('://openreview.net/', '://api2.openreview.net/')
            continue
        raise NeedsPDF('来源未提供可下载的原文')
    raise NeedsPDF('来源重定向次数过多')
