"""Generate profile analytics SVGs using GitHub's public repository metadata.

No private repository data is published. The only token used is the ephemeral
GitHub Actions GITHUB_TOKEN; no personal access token is required.
"""
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen

API = "https://api.github.com"
USER = os.environ.get("PROFILE_USER", "sahil3122k")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = Path("dist")
COLORS = {"JavaScript":"#f1e05a", "TypeScript":"#3178c6", "Python":"#3572a5",
          "Java":"#b07219","HTML":"#e34c26","CSS":"#563d7c","Shell":"#89e051",
          "Go":"#00add8","C":"#555555","C++":"#f34b7d","Dockerfile":"#384d54"}
FALLBACK = ["#67e8f9","#a78bfa","#f472b6","#38bdf8","#86efac","#fbbf24","#94a3b8"]

def api(path, **params):
    url = API + path + ("?" + urlencode(params) if params else "")
    headers = {"Accept":"application/vnd.github+json","User-Agent":"profile-analytics",
               "X-GitHub-Api-Version":"2022-11-28"}
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    with urlopen(Request(url, headers=headers), timeout=25) as response:
        return json.load(response)

def public_repos():
    repos = []
    page = 1
    while True:
        batch = api(f"/users/{quote(USER)}/repos", type="owner", per_page=100, page=page)
        repos.extend(r for r in batch if not r.get("private", True))
        if len(batch) < 100:
            return repos
        page += 1

def count_search(endpoint, q):
    try:
        result = api("/search/" + endpoint, q=q, per_page=1)
        return str(result["total_count"]) + ("+" if result.get("incomplete_results") else "")
    except Exception as exc:
        print(f"Search {endpoint} unavailable: {type(exc).__name__}", file=sys.stderr)
        return "—"

def txt(x,y,value,size=15,color="#e2e8f0",weight=400,anchor="start"):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>'

def canvas(title, content, note):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="480" height="256" viewBox="0 0 480 256" role="img" aria-label="'+escape(title)+'">'
            '<defs><linearGradient id="g"><stop stop-color="#22d3ee"/><stop offset="1" stop-color="#a78bfa"/></linearGradient></defs>'
            '<rect width="480" height="256" rx="12" fill="#0b1122"/><rect x=".5" y=".5" width="479" height="255" rx="12" fill="none" stroke="#253657"/>'
            '<g font-family="Segoe UI,Arial,sans-serif">'
            +txt(22,34,title,20,"#67e8f9",700)
            +'<path d="M22 46H458" stroke="url(#g)" opacity=".7"/>'
            +content+txt(22,237,note,10.5,"#94a3b8")+'</g></svg>')

def stats(repos):
    public_prs = count_search("issues",f"author:{USER} is:pr is:public")
    public_issues = count_search("issues",f"author:{USER} is:issue is:public")
    public_commits = count_search("commits",f"author:{USER} is:public")
    metrics = [("Public repositories",len(repos)),
               ("Stars earned",sum(r.get("stargazers_count",0) for r in repos)),
               ("Public PRs",public_prs),
               ("Public issues",public_issues),
               ("Indexed public commits",public_commits)]
    content=""
    for i,(label,value) in enumerate(metrics):
        y=72+i*32
        content += f'<rect x="22" y="{y-10}" width="6" height="6" rx="2" fill="{FALLBACK[i]}"/>'
        content += txt(38,y,label,14,"#cbd5e1")+txt(455,y,value,16,"#e0f2fe",700,"end")
        if i < len(metrics)-1:
            content += f'<path d="M22 {y+10} H458" stroke="#1e2c46"/>'
    return canvas("GitHub public activity",content,"Public repository and GitHub search data • refreshed daily")

def languages(repos):
    totals=Counter()
    for r in repos:
        if r.get("fork"):
            continue
        try:
            langs=api(f"/repos/{quote(USER)}/{quote(r['name'])}/languages")
            totals.update({key:int(value) for key,value in langs.items()})
        except Exception as exc:
            print(f"Language data unavailable for {r['name']}: {type(exc).__name__}",file=sys.stderr)
    total=sum(totals.values())
    if not total:
        return canvas("Most-used languages",txt(22,100,"No language data available",15),"Public non-fork repositories")
    top=totals.most_common(6)
    remainder=total-sum(v for _,v in top)
    if remainder:
        top.append(("Other",remainder))
    content='<clipPath id="bar"><rect x="22" y="65" width="436" height="13" rx="6.5"/></clipPath><g clip-path="url(#bar)">'
    pos=22
    for i,(name,count) in enumerate(top):
        width=436*count/total
        color=COLORS.get(name,FALLBACK[i%len(FALLBACK)])
        content+=f'<rect x="{pos:.2f}" y="65" width="{width:.2f}" height="13" fill="{color}"/>'
        pos+=width
    content+='</g>'
    for i,(name,count) in enumerate(top):
        x=22+(i%2)*220
        y=107+(i//2)*31
        color=COLORS.get(name,FALLBACK[i%len(FALLBACK)])
        content+=f'<circle cx="{x+5}" cy="{y-5}" r="5" fill="{color}"/>'
        content+=txt(x+17,y,name,12.5,"#dbeafe")+txt(x+204,y,f"{100*count/total:.1f}%",12.5,"#c4b5fd",500,"end")
    return canvas("Most-used languages",content,"Language bytes in original public repositories; not a skill rating")

def main():
    repos=public_repos()
    OUT.mkdir(exist_ok=True)
    (OUT/"profile-stats.svg").write_text(stats(repos),encoding="utf-8")
    (OUT/"profile-languages.svg").write_text(languages(repos),encoding="utf-8")
    print(f"Generated cards from {len(repos)} public repositories ({datetime.now(timezone.utc).date()})")

if __name__=="__main__":
    main()
