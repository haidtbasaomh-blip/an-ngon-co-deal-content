// ANW-17: read-only, full public-sitemap coverage incl. all restaurant directory pages.
// Does not approve drafts, mutate site, post to social, or follow affiliate redirects.
import fs from 'node:fs';
import assert from 'node:assert/strict';
// Schema.org food-establishment subclasses are valid for a place page.
const foodTypes=new Set(['Restaurant','LocalBusiness','FoodEstablishment','CafeOrCoffeeShop','Bakery','BarOrPub','Brewery','FastFoodRestaurant','IceCreamShop','Distillery','Winery']);
const normalizeType=t=>typeof t==='string'?t.replace(/^https?:\/\/schema\.org\//,''):'';
const hasPlaceType=types=>types.some(t=>foodTypes.has(normalizeType(t)));
assert.equal(hasPlaceType(['CafeOrCoffeeShop']),true);
assert.equal(hasPlaceType(['https://schema.org/Restaurant']),true);
assert.equal(hasPlaceType(['Article','WebPage','Organization']),false);
assert.equal(hasPlaceType(['https://untrusted.invalid/Restaurant']),false);
const base='https://an-ngon-co-deal.bvthn-1903.chatgpt.site';
function sharingMetadata(metas, url, robotsHeader) {
 const byProperty = key => metas.filter(tag => attr(tag, 'property').toLowerCase() === key)
   .map(tag => attr(tag, 'content').trim());
 const text = key => {
  const values = byProperty(key);
  return values.length === 1 && Boolean(values[0]);
 };
 const urls = byProperty('og:url');
 const robots = metas.filter(tag => ['robots', 'googlebot'].includes(attr(tag, 'name').toLowerCase()))
   .map(tag => attr(tag, 'content'));
 const noindex = [robotsHeader, ...robots].some(value => /\b(?:noindex|none)\b/i.test(value || ''));
 return { ogTitleOK: text('og:title'), ogTypeOK: text('og:type'),
          ogUrlOK: urls.length === 1 && urls[0] === url, noindex };
}

const report={checkedAt:new Date().toISOString(),site:base,readOnly:true,pages:[],errors:[],warnings:[],imageHosts:{},imagePaths:{},rightsEvidence:'not independently verified'};
const decode=s=>String(s||'').replace(/&amp;/g,'&').replace(/&#38;/g,'&').replace(/&quot;/g,'"');
const attr=(tag,key)=>{const m=tag.match(new RegExp('\\b'+key+'\\s*=\\s*["\\x27]([^"\\x27]*)["\\x27]','i'));return m?decode(m[1]):''};
async function fetchPage(url,accept='text/html'){
 const r=await fetch(url,{headers:{accept,'User-Agent':'Food-SEO-ReadOnly/1.0'},redirect:'manual',signal:AbortSignal.timeout(22000)});
 if(r.status!==200)throw Error('HTTP '+r.status);
 return { html: await r.text(), robotsHeader: r.headers.get('x-robots-tag') };
}
if (process.argv.includes('--metadata-selftest')) {
 const url = base + '/bai-viet/fixture/';
 const tags = ['<meta property="og:title" content="Food">', '<meta property="og:type" content="article">',
               '<meta property="og:url" content="' + url + '">'];
 assert.deepEqual(sharingMetadata(tags, url, null),
                  { ogTitleOK: true, ogTypeOK: true, ogUrlOK: true, noindex: false });
 assert.equal(sharingMetadata(tags, url, 'googlebot: noindex, follow').noindex, true);
 assert.equal(sharingMetadata([...tags, '<meta name="googlebot" content="none">'], url, null).noindex, true);
 assert.equal(sharingMetadata(tags, url + 'other', null).ogUrlOK, false);
 assert.equal(sharingMetadata([...tags, tags[2]], url, null).ogUrlOK, false);
 assert.equal(sharingMetadata(tags.slice(1), url, '').ogTitleOK, false);
 console.log('Food canonical and robots metadata checks passed');
 process.exit(0);
}
const fetchText = async (url, accept) => (await fetchPage(url, accept)).html;
const [siteMap,feed,robots]=await Promise.all([fetchText(base+'/sitemap.xml','application/xml'),fetchText(base+'/rss.xml','application/rss+xml'),fetchText(base+'/robots.txt','text/plain')]);
const sitemapUrls=[...siteMap.matchAll(/<loc>([^<]+)<\/loc>/gi)].map(x=>decode(x[1].trim()));
const rssUrls=[...feed.matchAll(/<item[\s>][\s\S]*?<link>([^<]+)<\/link>/gi)].map(x=>decode(x[1].trim()));
const urls=[...new Set(sitemapUrls)];
if(sitemapUrls.length!==urls.length)report.errors.push('Duplicate sitemap loc');
if(!rssUrls.length)report.errors.push('RSS empty');
if(rssUrls.length!==new Set(rssUrls).size)report.errors.push('Duplicate RSS items');
if(rssUrls.some(x=>!urls.includes(x)))report.errors.push('RSS URL missing from sitemap');
if(robots.includes('Disallow: /bai-viet/'))report.errors.push('robots.txt blocks published articles');
let index=0;
await Promise.all(Array.from({length:4},async()=>{
 while(index<urls.length){
  const url=urls[index++];
  if(!url.startsWith(base+'/') && url!==base) {report.errors.push('Off-origin sitemap URL');continue;}
  const path=url.slice(base.length)||'/';
  try{
   const {html, robotsHeader}=await fetchPage(url);
   const head=html.match(/<head\b[^>]*>([\s\S]*?)<\/head>/i)?.[1] || '';
   const links=[...head.matchAll(/<link\b[^>]*>/gi)].map(x=>x[0]);
   const metas=[...head.matchAll(/<meta\b[^>]*>/gi)].map(x=>x[0]);
   const canonical=links.filter(x=>attr(x,'rel').toLowerCase()==='canonical').map(x=>attr(x,'href'));
   const share=sharingMetadata(metas,url,robotsHeader);
   const ogImg=metas.filter(x=>attr(x,'property').toLowerCase()==='og:image').map(x=>attr(x,'content'));
   const desc=metas.filter(x=>attr(x,'name').toLowerCase()==='description').map(x=>attr(x,'content'));
   const scripts=[...html.matchAll(/<script\b[^>]*type=["\x27]application\/ld\+json["\x27][^>]*>([\s\S]*?)<\/script>/gi)].map(x=>x[1]);
   const nodes=[];
   for(const content of scripts){try{
     const json=JSON.parse(content);
     const v=Array.isArray(json)?json:[json];
     for(const j of v){nodes.push(j);if(Array.isArray(j['@graph']))nodes.push(...j['@graph']);}
   }catch(e){report.errors.push(path+' invalid JSON-LD')}}
   const types=[...new Set(nodes.flatMap(j=>[].concat(j['@type']||[])))];
   const isArticle=path.startsWith('/bai-viet/');
   const isPlace=path.startsWith('/dia-diem/');
   if(canonical.length!==1||canonical[0]!==url)report.errors.push(path+' canonical mismatched');
   if(share.noindex)report.errors.push(path+' wrongly noindex');
   if(!share.ogTitleOK)report.errors.push(path+' OG title missing or repeated');
   if(!share.ogTypeOK)report.errors.push(path+' OG type missing or repeated');
   if(!share.ogUrlOK)report.errors.push(path+' OG URL missing, repeated or mismatched');
   if(desc.length!==1||desc[0].trim().length<20)report.errors.push(path+' description missing/short');
   if(ogImg.length!==1||!ogImg[0])report.errors.push(path+' OG image missing');
   if(isArticle&&!types.some(t=>['Article','BlogPosting','NewsArticle'].includes(t)))report.errors.push(path+' Article JSON-LD missing');
   if(isPlace&&!hasPlaceType(types))report.errors.push(path+' LocalBusiness/FoodEstablishment JSON-LD missing; observed types: '+JSON.stringify(types));
   let imageHost='',imagePath='';
   if(ogImg[0]){try{const u=new URL(ogImg[0],base);imageHost=u.hostname;imagePath=u.pathname;report.imageHosts[imageHost]=(report.imageHosts[imageHost]||0)+1;report.imagePaths[imagePath]=(report.imagePaths[imagePath]||0)+1;}catch{report.errors.push(path+' malformed OG image URL');}}
   report.pages.push({path,status:200,kind:isArticle?'article':isPlace?'place':'other',canonicalOK:canonical.length===1&&canonical[0]===url,descriptionOK:desc.length===1&&desc[0].trim().length>=20,ogImageHost:imageHost,ogImagePath:imagePath,jsonLdTypes:types,...share});
  }catch(err){report.errors.push(path+' '+String(err.message||err).slice(0,140));}
 }
}));
report.pages.sort((a,b)=>a.path.localeCompare(b.path));
report.counts={totalSitemap:urls.length,rss: rssUrls.length,articles:report.pages.filter(x=>x.kind==='article').length,places:report.pages.filter(x=>x.kind==='place').length,reviewed:report.pages.length};
report.sharingCounts=Object.fromEntries(['ogTitleOK','ogTypeOK','ogUrlOK','noindex'].map(
 key=>[key,report.pages.filter(page=>page[key]).length]));
report.unknownImageRights=Object.keys(report.imageHosts).filter(h=>h!==new URL(base).hostname);
if(report.unknownImageRights.length)report.warnings.push('OG image on external hosts: '+report.unknownImageRights.join(', '));
report.decision=report.errors.length?'FAIL':report.warnings.length?'REVIEW':'PASS_METADATA_ONLY';
fs.mkdirSync('reports',{recursive:true});
fs.writeFileSync('reports/food-anw17-full-seo.json',JSON.stringify(report,null,2)+'\n','utf8');
console.log(JSON.stringify({decision:report.decision,counts:report.counts,sharingCounts:report.sharingCounts,imageHosts:report.imageHosts,imagePaths:report.imagePaths,errors:report.errors.slice(0,25),warnings:report.warnings,rightsEvidence:report.rightsEvidence,placeSchema:report.pages.filter(p=>p.kind==='place').map(p=>({path:p.path,types:p.jsonLdTypes,valid:hasPlaceType(p.jsonLdTypes)})),sharedBrandCoverCount:report.imagePaths['/assets/brand-cover.webp']||0},null,2));
if(report.errors.length)process.exitCode=1;
