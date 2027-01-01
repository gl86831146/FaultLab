import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
assert.ok(process.env.TEST_PORT)
const base='http://127.0.0.1:'+process.env.TEST_PORT
const browser=await chromium.launch({channel:'msedge',headless:true})
try{
 const page=await browser.newPage({viewport:{width:1440,height:900}})
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 page.setDefaultTimeout(8000)
 await page.goto(base+'/next/')
 await page.locator('.chart polyline').waitFor()
 const first=await page.locator('.chart polyline').getAttribute('points')
 await page.getByText('柴油机',{exact:true}).click()
 await page.locator('.chart polyline[points]').waitFor()
 assert.notEqual(await page.locator('.chart polyline').getAttribute('points'),first)
 if(process.env.PREVIEW_DIR)await page.screenshot({path:process.env.PREVIEW_DIR+'/desktop.png'})
 await page.getByText('柴油机微弱故障如何检测？').click()
 await page.getByRole('status').filter({hasText:'条结果'}).waitFor()
 await page.locator('article').first().waitFor()
 await page.getByRole('link',{name:'全部工具'}).click()
 const urls=await page.locator('.tools a').evaluateAll(a=>a.map(x=>x.getAttribute('href')))
 const legacy=await (await page.request.get(base+'/')).text()
 assert.equal(urls.length,23)
 for(const u of urls)assert.ok(legacy.includes('href="'+u.slice(1)+'"'),u)
 await page.setViewportSize({width:390,height:844})
 await page.getByRole('button',{name:'导航'}).click()
 await page.getByRole('link',{name:'科研工作台',exact:true}).click()
 await page.locator('.chart polyline').waitFor()
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 if(process.env.PREVIEW_DIR)await page.screenshot({path:process.env.PREVIEW_DIR+'/mobile.png',fullPage:true})
 assert.deepEqual(errors,[])
 console.log('PASS: sample switching, local search, 23 destinations, mobile navigation')
}finally{await browser.close()}
