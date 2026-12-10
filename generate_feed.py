import json, urllib.request, urllib.parse, xml.etree.ElementTree as E
from decimal import Decimal, InvalidOperation
from pathlib import Path
DB='https://zfihwiolrxddfphehngt.supabase.co'
KEY='sb_publishable_U_bLYn66mCOH_liYsGEDFw_bL2WzC6K'
SITE='https://gsenterprisesdigital-sudo.github.io/website/'
def request(path, params=None, body=None, offset=0):
    url=DB+'/rest/v1/'+path+('?' + urllib.parse.urlencode(params) if params else '')
    req=urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, headers={'apikey':KEY,'Content-Type':'application/json','Range':f'{offset}-{offset+499}','Range-Unit':'items'})
    with urllib.request.urlopen(req,timeout=40) as r: return json.load(r)
def all_rows(path,params=None,body=None):
    rows=[]
    for offset in range(0,100000,500):
        page=request(path,params,body,offset); rows.extend(page)
        if len(page)<500:return rows
    raise RuntimeError('Pagination limit reached')
def main():
    products=all_rows('puja_products',{'select':'id,sku,name,brand,category,description,packing,stock_status,published','published':'eq.true','order':'id'})
    images=all_rows('puja_images',{'select':'id,product_id,path,position','order':'id'})
    cats=all_rows('puja_categories',{'select':'id,name,active','order':'id'})
    catalogues=all_rows('puja_catalogues',{'select':'id,slug,active,access,show_prices','order':'id'})
    if not any(c['slug']=='retail' and c['active'] and c['access']=='public' and c['show_prices'] for c in catalogues):raise RuntimeError('Public retail catalogue unavailable')
    try: prices=all_rows('rpc/puja_catalogue_items_v2',body={'p_slug':'retail'})
    except urllib.error.HTTPError as e:
        if e.code!=404:raise
        prices=all_rows('rpc/puja_catalogue_items',body={'p_slug':'retail'})
    prices={str(p['product_id']):p for p in prices}; hidden={c['name'] for c in cats if c['active'] is False}; photos={}
    for im in sorted(images,key=lambda x:x.get('position') or 0):
        if im.get('path'):photos.setdefault(str(im['product_id']),[]).append(im['path'])
    ns='http://base.google.com/ns/1.0'; E.register_namespace('g',ns); root=E.Element('rss',version='2.0'); ch=E.SubElement(root,'channel')
    for k,v in [('title','GS Enterprises Pooja Shop'),('link',SITE),('description','Public retail product catalogue')]:E.SubElement(ch,k).text=v
    count=0; skipped=[]
    for p in products:
        pid=str(p['id']); pr=prices.get(pid); pics=photos.get(pid,[])
        if not pr or p.get('category') in hidden:continue
        try: amount=Decimal(str(pr.get('price'))); valid=amount.is_finite() and amount>0
        except (InvalidOperation,ValueError):valid=False
        if not valid or not pics or not p.get('name') or not p.get('description') or p.get('stock_status') not in ('available','unavailable') or int(pr.get('minimum_qty') or 1)!=1:
            skipped.append(pid);continue
        item=E.SubElement(ch,'item'); title=' '.join(filter(None,[p['name'],p.get('packing') if p.get('packing') and p['packing'].lower() not in p['name'].lower() else '']))
        image=lambda path:DB+'/storage/v1/object/public/puja-public-images/'+urllib.parse.quote(path,safe='/')
        fields={'id':pid,'title':title[:150],'description':p['description'][:5000],'link':SITE+'?product='+urllib.parse.quote(pid,safe=''),'image_link':image(pics[0]),'availability':'in_stock' if p['stock_status']=='available' else 'out_of_stock','price':f'{amount:.2f} INR','condition':'new','brand':p.get('brand'),'product_type':p.get('category')}
        for k,v in fields.items():
            if v:E.SubElement(item,'{'+ns+'}'+k).text=str(v)
        for pic in list(dict.fromkeys(pics[1:]))[:10]:E.SubElement(item,'{'+ns+'}additional_image_link').text=image(pic)
        count+=1
    if not count:raise RuntimeError('No eligible products; refusing to overwrite feed')
    E.ElementTree(root).write('merchant-feed.xml',encoding='utf-8',xml_declaration=True)
    print(f'Exported {count}; skipped {len(skipped)}: {skipped}')
if __name__=='__main__':main()
