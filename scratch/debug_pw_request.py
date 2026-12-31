import asyncio
import os
from playwright.async_api import async_playwright

async def run():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        login_resp = await context.request.post(
            'https://gari-team.vercel.app/api/v1/auth/login',
            headers={'Content-Type': 'application/json'},
            data={'email': 'farmer_nguyen@agritech.vn', 'password': 'NongNghiepBenVung2026!'}
        )
        print('Login status:', login_resp.status)
        page = await context.new_page()
        
        async def on_req(req):
            if 'diagnose' in req.url:
                print('--- REQUEST ---')
                print('URL:', req.url)
                print('METHOD:', req.method)
                print('HEADERS:', req.headers)
                buf = req.post_data_buffer
                print('POST DATA LENGTH:', len(buf) if buf else 0)
                if buf and len(buf) < 1000:
                    print('POST DATA:', buf)
                
        async def on_resp(resp):
            if 'diagnose' in resp.url:
                print('--- RESPONSE ---')
                print('STATUS:', resp.status)
                print('HEADERS:', resp.headers)
                body = await resp.text()
                print('BODY:', body[:1000])

        page.on('request', on_req)
        page.on('response', on_resp)
        await page.goto('https://gari-team.vercel.app/frontend2/predict.html', wait_until='networkidle')
        file_input = await page.wait_for_selector('#fileInput', state='attached')
        await file_input.set_input_files(os.path.abspath('test_leaf.jpg'))
        await page.evaluate("document.getElementById('fileInput').dispatchEvent(new Event('change'))")
        await page.wait_for_timeout(2000)
        btn = await page.wait_for_selector('#btnPredict')
        await btn.click()
        await page.wait_for_timeout(6000)
        await browser.close()

if __name__ == '__main__':
    asyncio.run(run())
