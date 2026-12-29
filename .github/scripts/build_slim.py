#!/usr/bin/env python3
"""从仓库里的 已优化.yaml 生成 nodes-slim.yaml（去重、地区重命名、补国内直连规则和 DNS、按地区分组）。"""
import collections
import os
import re
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, '已优化.yaml')
DST = os.path.join(ROOT, 'nodes-slim.yaml')

FLAG = {'🇺🇸': '美国', '🇭🇰': '香港', '🇯🇵': '日本', '🇹🇼': '台湾', '🇸🇬': '新加坡', '🇰🇷': '韩国', '🇮🇩': '印尼', '🇳🇱': '荷兰', '🇻🇳': '越南', '🇮🇳': '印度'}
CODE = {'US': '美国', 'HK': '香港', 'JP': '日本', 'TW': '台湾', 'SG': '新加坡', 'KR': '韩国', 'ID': '印尼', 'NL': '荷兰', 'IN': '印度', 'VN': '越南', 'TH': '泰国', 'GB': '英国', 'UK': '英国', 'DE': '德国', 'FR': '法国', 'CA': '加拿大', 'RU': '俄罗斯', 'TR': '土耳其', 'PH': '菲律宾', 'MY': '马来', 'AU': '澳洲', 'BR': '巴西'}
ORDER = ['香港', '台湾', '日本', '新加坡', '韩国', '美国', '荷兰', '印度', '印尼', '越南', '其他']


def region_of(name):
    for flag, reg in FLAG.items():
        if name.startswith(flag):
            return reg
    if name.startswith('美国'):
        return '美国'
    if name.startswith('香港'):
        return '香港'
    m = re.match(r'^([A-Z]{2})-', name)
    if m and m.group(1) in CODE:
        return CODE[m.group(1)]
    return '其他'


def main():
    src = yaml.safe_load(open(SRC, encoding='utf-8'))
    seen, dedup = set(), []
    for p in src.get('proxies') or []:
        key = (p.get('type'), str(p.get('server')), str(p.get('port')))
        if key in seen:
            continue
        seen.add(key)
        dedup.append(p)

    buckets = collections.OrderedDict()
    for p in dedup:
        buckets.setdefault(region_of(p.get('name', '')), []).append(p)

    regions = [r for r in ORDER if r in buckets]
    proxies, members = [], {}
    for r in regions:
        members[r] = []
        for i, p in enumerate(buckets[r], 1):
            q = {k: v for k, v in p.items() if k != 'name' and v not in ('', None)}
            name = f'{r}-{i:03d}'
            proxies.append({'name': name, **q})
            members[r].append(name)

    out = {
        'mixed-port': 7890,
        'allow-lan': False,
        'mode': 'rule',
        'log-level': 'info',
        'ipv6': False,
        'unified-delay': True,
        'tcp-concurrent': True,
        'dns': {
            'enable': True,
            'nameserver': ['https://223.5.5.5/dns-query', 'https://doh.pub/dns-query'],
            'fallback': ['https://1.1.1.1/dns-query'],
        },
        'proxies': proxies,
        'proxy-groups': [
            {'name': '手动选择', 'type': 'select', 'proxies': ['自动选择'] + regions + ['DIRECT']},
            {'name': '自动选择', 'type': 'url-test', 'url': 'http://www.gstatic.com/generate_204', 'interval': 600, 'tolerance': 50, 'lazy': True, 'proxies': regions},
        ],
        'rules': [
            'DOMAIN-SUFFIX,cn,DIRECT',
            'GEOIP,CN,DIRECT',
            'AND,((NETWORK,UDP),(DST-PORT,3478-3479/5349)),REJECT',
            'AND,((NETWORK,UDP),(DST-PORT,19302-19310)),REJECT',
            'AND,((NETWORK,UDP),(DST-PORT,443)),REJECT',
            'MATCH,手动选择',
        ],
    }
    for r in regions:
        out['proxy-groups'].append({'name': r, 'type': 'url-test', 'url': 'http://www.gstatic.com/generate_204', 'interval': 600, 'tolerance': 50, 'lazy': True, 'proxies': members[r]})

    class D(yaml.SafeDumper):
        pass

    D.add_representer(type(None), lambda d, v: d.represent_scalar('tag:yaml.org,2002:null', ''))
    txt = yaml.dump(out, Dumper=D, allow_unicode=True, sort_keys=False, width=1000)
    with open(DST, 'w', encoding='utf-8') as f:
        f.write(txt)
    print('proxies:', len(proxies), {r: len(members[r]) for r in regions})


if __name__ == '__main__':
    main()
