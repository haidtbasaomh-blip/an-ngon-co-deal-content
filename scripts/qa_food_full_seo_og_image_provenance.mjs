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
function localImageUrl(value) {
 const url = new URL(value, base);
 return url.origin === base && !url.username && !url.password
   && !url.search && !url.hash && /^\/assets\/[A-Za-z0-9._/-]+\.(?:webp|jpe?g|png)$/i.test(url.pathname)
   && !url.pathname.split('/').includes('..') ? url.href : null;
}
function imageFormatMatches(contentType, bytes) {
 const mime = (contentType || '').split(';')[0].trim().toLowerCase();
 if (mime === 'image/webp') {
  return bytes.length >= 12 && bytes.toString('ascii', 0, 4) === 'RIFF'
    && bytes.toString('ascii', 8, 12) === 'WEBP';
 }
 if (mime === 'image/jpeg') return bytes.subarray(0, 3).toString('hex') === 'ffd8ff';
 if (mime === 'image/png') return bytes.subarray(0, 8).toString('hex') === '89504e470d0a1a0a';
 return false;
}
async function probeImage(url) {
 const response = await fetch(url, {
  redirect: 'manual',
  headers: { accept: 'image/webp,image/jpeg,image/png', range: 'bytes=0-11', 'User-Agent': 'Food-SEO-ReadOnly/1.0' },
  signal: AbortSignal.timeout(12000)
 });
 const mime = response.headers.get('content-type')?.split(';')[0].trim() ?? null;
 const result = { status: response.status, mime, mediaSignatureOK: false };
 if (![200, 206].includes(response.status) || !response.body
     || (response.status === 206 && !/^bytes 0-\d+\/(?:\d+|\*)$/.test(response.headers.get('content-range') || ''))) {
  await response.body?.cancel();
  return result;
 }
 const reader = response.body.getReader();
 const prefix = Buffer.alloc(12);
 let size = 0;
 try {
  while (size < prefix.length) {
   const {value, done} = await reader.read();
   if (done) break;
   const count = Math.min(value.length, prefix.length - size);
   prefix.set(value.subarray(0, count), size);
   size += count;
  }
 } finally {
  await reader.cancel();
 }
 result.mediaSignatureOK = imageFormatMatches(mime, prefix.subarray(0, size));
 return result;
}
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
 assert.equal(localImageUrl('/assets/brand-cover.webp'), base + '/assets/brand-cover.webp');
 assert.equal(localImageUrl('https://example.invalid/assets/brand-cover.webp'), null);
 assert.equal(localImageUrl('/assets/brand-cover.webp?preview=1'), null);
 assert.equal(imageFormatMatches('image/webp', Buffer.from('RIFF1234WEBP')), true);
 assert.equal(imageFormatMatches('image/jpeg', Buffer.from('ffd8ff', 'hex')), true);
 assert.equal(imageFormatMatches('image/png', Buffer.from('89504e470d0a1a0a', 'hex')), true);
 assert.equal(imageFormatMatches('image/jpeg', Buffer.from('<html>')), false);
 const fixtureImage = base + '/assets/brand-cover.webp';
 const originalFetch = globalThis.fetch;
 try {
  globalThis.fetch = async (imageUrl, options) => {
   assert.equal(imageUrl, fixtureImage);
   assert.equal(options.redirect, 'manual');
   assert.equal(options.headers.range, 'bytes=0-11');
   return new Response('RIFF1234WEBP', {
    status: 206, headers: {'content-type': 'image/webp', 'content-range': 'bytes 0-11/4096'}
   });
  };
  assert.equal((await probeImage(fixtureImage)).mediaSignatureOK, true);
  globalThis.fetch = async () => new Response('<html>', {status: 200, headers: {'content-type': 'image/jpeg'}});
  assert.equal((await probeImage(fixtureImage)).mediaSignatureOK, false);
  globalThis.fetch = async () => new Response(null, {status: 302, headers: {location: 'https://example.invalid'}});
  assert.equal((await probeImage(fixtureImage)).mediaSignatureOK, false);
 } finally {
  globalThis.fetch = originalFetch;
 }
 console.log('Food canonical, robots and image signature checks passed');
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
   let imageHost='',imagePath='',imageUrl=null;
   if(ogImg[0]){try{const u=new URL(ogImg[0],url);imageHost=u.hostname;imagePath=u.pathname;imageUrl=localImageUrl(u.href);report.imageHosts[imageHost]=(report.imageHosts[imageHost]||0)+1;report.imagePaths[imagePath]=(report.imagePaths[imagePath]||0)+1;}catch{report.errors.push(path+' malformed OG image URL');}}
   report.pages.push({path,status:200,kind:isArticle?'article':isPlace?'place':'other',canonicalOK:canonical.length===1&&canonical[0]===url,descriptionOK:desc.length===1&&desc[0].trim().length>=20,ogImageHost:imageHost,ogImagePath:imagePath,ogImageProbeUrl:imageUrl,jsonLdTypes:types,...share});
  }catch(err){report.errors.push(path+' '+String(err.message||err).slice(0,140));}
 }
}));
report.pages.sort((a,b)=>a.path.localeCompare(b.path));
report.counts={totalSitemap:urls.length,rss: rssUrls.length,articles:report.pages.filter(x=>x.kind==='article').length,places:report.pages.filter(x=>x.kind==='place').length,reviewed:report.pages.length};
report.sharingCounts=Object.fromEntries(['ogTitleOK','ogTypeOK','ogUrlOK','noindex'].map(
 key=>[key,report.pages.filter(page=>page[key]).length]));
const imageUrls = [...new Set(report.pages.flatMap(page => page.ogImageProbeUrl ? [page.ogImageProbeUrl] : []))].sort();
const imageResults = new Map();
let imageIndex = 0;
await Promise.all(Array.from({length: Math.min(4, imageUrls.length)}, async () => {
 while (imageIndex < imageUrls.length) {
  const url = imageUrls[imageIndex++];
  let result;
  try { result = await probeImage(url); }
  catch (err) { result = { status: null, mime: null, mediaSignatureOK: false, error: err.name }; }
  imageResults.set(url, result);
 }
}));
for (const url of imageUrls) {
 if (!imageResults.get(url).mediaSignatureOK) report.errors.push(new URL(url).pathname + ' OG image delivery check failed');
}
for (const page of report.pages) {
 page.ogImageDelivery = imageResults.get(page.ogImageProbeUrl) ?? null;
 delete page.ogImageProbeUrl;
}
report.imageDelivery = {
 distinctAssetsChecked: imageUrls.length,
 distinctAssetsPassed: [...imageResults.values()].filter(result => result.mediaSignatureOK).length,
 pagesPassed: report.pages.filter(page => page.ogImageDelivery?.mediaSignatureOK).length,
 pagesNotChecked: report.pages.filter(page => page.ogImageDelivery === null).length
};
if (report.imageDelivery.pagesNotChecked) {
 report.warnings.push('Some OG images were outside the permitted local asset paths');
}
report.unknownImageRights=Object.keys(report.imageHosts).filter(h=>h!==new URL(base).hostname);
if(report.unknownImageRights.length)report.warnings.push('OG image on external hosts: '+report.unknownImageRights.join(', '));
report.decision=report.errors.length?'FAIL':report.warnings.length?'REVIEW':'PASS_METADATA_ONLY';
fs.mkdirSync('reports',{recursive:true});
fs.writeFileSync('reports/food-anw17-full-seo.json',JSON.stringify(report,null,2)+'\n','utf8');
console.log(JSON.stringify({decision:report.decision,counts:report.counts,sharingCounts:report.sharingCounts,imageDelivery:report.imageDelivery,imageHosts:report.imageHosts,imagePaths:report.imagePaths,errors:report.errors.slice(0,25),warnings:report.warnings,rightsEvidence:report.rightsEvidence,placeSchema:report.pages.filter(p=>p.kind==='place').map(p=>({path:p.path,types:p.jsonLdTypes,valid:hasPlaceType(p.jsonLdTypes)})),sharedBrandCoverCount:report.imagePaths['/assets/brand-cover.webp']||0},null,2));
if(report.errors.length)process.exitCode=1;
