'use strict';
// PR #32 behavioral acceptance for the Android-transformed HTML.
// All HTTP is local and mocked. No real API credentials or paid calls.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const { chromium } = require('playwright');

const html = fs.readFileSync('.nova-pr32-test.html', 'utf8');
const state = {
  messages: [], memories: [], attachments: [], learning_topics: [],
  memory_candidates: [], recent_knowledge: [], knowledge_count: 0,
  auto_learning: false, configured: true, monthly_estimate_usd: 0,
  internal_cap_usd: 8
};
const server = http.createServer((req, res) => {
  if (req.method === 'GET' && req.url === '/') {
    res.writeHead(200, {'content-type':'text/html; charset=utf-8'});
    res.end(html); return;
  }
  // POST /api/chat is intercepted and intentionally held by Playwright.
  if (req.method === 'POST') {
    res.writeHead(403, {'content-type':'application/json'});
    res.end(JSON.stringify({error:'Unexpected test request'})); return;
  }
  const payload = req.url === '/api/state' ? state :
    req.url === '/api/files' ? {attachments: []} :
    req.url === '/api/learning/state' ? {
      enabled:false, topics:[], candidates:[], knowledge_count:0,
      recent_knowledge:[]
    } :
    req.url === '/api/quality/state' ? {
      stats:{}, lessons:[], proposals:[]
    } : {};
  res.writeHead(200, {'content-type':'application/json', 'cache-control':'no-store'});
  res.end(JSON.stringify(payload));
});
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
async function poll(check, label) {
  const deadline = Date.now() + 8000;
  while (Date.now() < deadline) {
    if (await check()) return;
    await delay(30);
  }
  throw new Error('Timed out: ' + label);
}
let browser, port, passed=0, failed=0;
async function test(name, fn) {
  const context = await browser.newContext({
    viewport: {width:360,height:780},
    deviceScaleFactor: 3,
    isMobile:true,hasTouch:true
  });
  const page = await context.newPage();
  const pending = [];
  const jsErrors = [];
  const storage = {draft:'', attempts:[], writable:true, preferences:null};
  page.on('pageerror', err => jsErrors.push(String(err)));
  await page.route('**/_nova/local/status', route =>
    route.fulfill({json:{mode:'cloud', model:null, busy:false, preferences:storage.preferences}}));
  await page.route('**/_nova/preferences', route=>{
    storage.preferences=route.request().postDataJSON();
    return route.fulfill({json:storage.preferences});
  });
  await page.route('**/_nova/local/mode', route =>
    route.fulfill({json:{mode:'cloud'}}));
  await page.route('**/_nova/draft', async route => {
    let status = 200;
    let payload = {draft:storage.draft, attempts:storage.attempts};
    if (route.request().method() === 'POST') {
      const incoming = route.request().postDataJSON();
      if (incoming.attempts.length && storage.beforeAttemptSave) {
        await storage.beforeAttemptSave();
      }
      if (storage.writable) {
        Object.assign(storage,incoming);
        payload = {saved:true};
      } else {
        status = 500;
        payload = {error:'Não foi possível guardar o rascunho local.'};
      }
    }
    await route.fulfill({status,contentType:'application/json',body:JSON.stringify(payload)});
  });
  await page.route('**/api/chat', route => {
    pending.push({route, body:route.request().postDataJSON()});
    // Held until explicitly completed. This simulates a slow network.
  });
  try {
    const nav = await page.goto('http://127.0.0.1:' + port + '/', {waitUntil:'domcontentloaded'});
    const found=await page.locator('#send').count();
    if(found!==1) {
      const snap=(await page.content()).slice(0,900);
      throw new Error('UI not present: HTTP='+String(nav?.status())+' URL='+page.url()+' HTML='+snap+' errors='+jsErrors.join('; '));
    }
    await fn(page,pending,storage);
    if (jsErrors.length) throw new Error('Uncaught browser exceptions: ' + jsErrors.join(' / '));
    passed++;
    console.log('PASS ' + name);
  } catch (e) {
    failed++;
    console.error('FAIL ' + name + ': ' + (e.stack||String(e)));
  } finally {
    for (const p of pending) {
      try {await p.route.abort('failed');} catch (_) {}
    }
    await context.close();
  }
}
async function submit(page,pending,text) {
  await page.locator('#question').fill(text);
  await page.locator('#send').click();
  await poll(() => pending.length===1, 'one chat POST');
  assert.equal(pending[0].body.message,text.trim());
}
async function finished(page) {
  await poll(async() => !(await page.locator('#send').isDisabled()), 'send completes');
}
(async () => {
  await new Promise(resolve => server.listen(0,'127.0.0.1',resolve));
  port = server.address().port;
  browser = await chromium.launch({headless:true});
  try {
    await test('local sends a persisted UUID, streams, and preserves the next draft', async (page,pending,storage)=>{
      let started, finishLocal;
      const finish=new Promise(resolve=>{finishLocal=resolve;});
      await page.route('**/_nova/local/status', route=>route.fulfill({
        json:{mode:'local_gguf',model:{label:'Qwen fixture'},busy:false}
      }));
      await page.route('**/_nova/local/start', async route=>{
        started=route.request().postDataJSON();
        await route.fulfill({status:202,json:{state:'generating',text:'Olá',chat_id:4}});
      });
      await page.route('**/_nova/local/result?*', async route=>{
        await finish;
        await route.fulfill({json:{state:'finished',text:'Olá, mundo.',chat_id:4,persisted:true}});
      });
      await page.reload({waitUntil:'domcontentloaded'});
      await page.locator('#localChoose').waitFor({state:'visible'});
      await page.locator('#question').fill('mensagem local');
      await page.locator('#send').click();
      await poll(()=>!!started,'local start');
      assert.match(started.turn,/^[a-z0-9-]{36}$/);
      assert.equal(storage.attempts[0].id,started.turn);
      assert.equal(started.research,false);
      assert.equal(pending.length,0);
      await page.getByText('Olá',{exact:true}).waitFor({state:'visible'});
      await page.locator('#question').fill('rascunho seguinte');
      finishLocal();
      await finished(page);
      await poll(()=>storage.draft==='rascunho seguinte' && storage.attempts.length===0,'local draft persists');
      assert.match(await page.locator('.msg.assistant').last().innerText(),/Olá, mundo/);
      assert.equal(pending.length,0);
    });
    await test('search consent and theme persist across an independent WebView origin', async (page,pending,storage)=>{
      await page.evaluate(()=>{
        const research=document.getElementById('research');
        research.checked=true;
        research.dispatchEvent(new Event('change',{bubbles:true}));
        document.getElementById('novaThemeToggle').click();
      });
      await poll(()=>storage.preferences?.research===true && storage.preferences?.theme==='paper','preferences persisted');
      await page.evaluate(()=>localStorage.clear());
      await page.reload({waitUntil:'domcontentloaded'});
      await poll(()=>page.evaluate(()=>document.documentElement.dataset.novaTheme==='paper'
        && document.getElementById('research').checked),'preferences restored');
      assert.equal(pending.length,0);
    });
    await test('P0 rejection preserves concurrent multiline B and makes A copyable', async (page, pending) => {
      const a='PERGUNTA A';
      const b='  rascunho B  \n  linha 2 com espaços  \n';
      await submit(page,pending,a);
      await page.locator('#question').fill(b);
      await pending[0].route.fulfill({
        status:400,contentType:'application/json',
        body:JSON.stringify({error:'OpenRouter não configurado. Configura a chave.'})
      });
      await finished(page);
      assert.equal(await page.locator('#question').inputValue(),b);
      assert.equal(await page.locator('.nova-recover-draft').inputValue(),a);
      assert.equal(await page.locator('.nova-recover-draft').getAttribute('readonly'),'');
      assert.equal(pending.length,1);
    });
    await test('P0 rejection restores A if no newer editor input',async(page,pending)=>{
      await submit(page,pending,'A para recuperar');
      await pending[0].route.fulfill({
        status:400,contentType:'application/json',
        body:JSON.stringify({error:'OpenRouter não configurado. Configura a chave.'})
      });
      await finished(page);
      assert.equal(await page.locator('#question').inputValue(),'A para recuperar');
      assert.equal(pending.length,1);
    });
    await test('P0 transport timeout retains B, no retry and unknown outcome',async(page,pending)=>{
      const b='  segundo texto\ncom nova linha  ';
      await submit(page,pending,'A com resposta incerta');
      await page.locator('#question').fill(b);
      await pending[0].route.abort('timedout');
      await finished(page);
      assert.equal(await page.locator('#question').inputValue(),b);
      assert.equal(pending.length,1);
      assert.match(await page.locator('.msg.system').last().innerText(),
        /Não foi possível confirmar o resultado|resultado.*desconhecido/i);
    });
    await test('P0 recovers exact B and interrupted A after WebView reload without sending', async(page,pending,storage)=>{
      const a='  A antes do reinício  ';
      const b='  B-line 1 \n linha 2  \n';
      await submit(page,pending,a);
      await page.locator('#question').fill(b);
      await poll(()=>storage.draft===b && storage.attempts.length===1,'local draft persisted');
      await page.reload({waitUntil:'domcontentloaded'});
      await poll(async()=>!(await page.locator('#send').isDisabled()),'restored draft loaded');
      assert.equal(await page.locator('#question').inputValue(),b);
      assert.equal(await page.locator('.nova-recover-draft').inputValue(),a);
      assert.equal(pending.length,1);
      await page.getByRole('button',{name:'Dispensar texto guardado'}).click();
      await poll(()=>storage.attempts.length===0,'dismissal persisted');
      assert.equal(storage.draft,b);
    });
    await test('P0 keeps the original draft and skips inference when local write fails', async(page,pending,storage)=>{
      storage.writable=false;
      const original='  texto que ainda não foi enviado  ';
      await page.locator('#question').fill(original);
      await page.locator('#send').click();
      await finished(page);
      assert.equal(await page.locator('#question').inputValue(),original);
      assert.match(await page.locator('.msg.system').last().innerText(),/rascunho no dispositivo/);
      assert.equal(pending.length,0);
    });
    await test('P0 keeps the exact paid model confirmed before saving locally',async(page,pending,storage)=>{
      let resume;
      const held = new Promise(resolve => { resume=resolve; });
      let savingAttempt=false;
      storage.beforeAttemptSave = async() => { savingAttempt=true; await held; };
      page.once('dialog', dialog => dialog.accept());
      await page.locator('#model').selectOption('paid_luna');
      await page.locator('#question').fill('Teste sintético de consentimento');
      try {
        await page.locator('#send').click();
        await poll(()=>savingAttempt,'attempt save started');
        await page.locator('#model').selectOption('paid_sonnet');
      } finally {
        resume();
      }
      await poll(()=>pending.length===1,'one simulated chat request');
      assert.equal(pending[0].body.model,'paid_luna');
      assert.equal(pending[0].body.paid_consent,true);
    });
    await test('P0 successful A never overwrites B', async(page,pending)=>{
      const b='  B continua\n  intacta  ';
      await submit(page,pending,'A respondida');
      await page.locator('#question').fill(b);
      await pending[0].route.fulfill({
        status:200,contentType:'application/json',
        body:JSON.stringify({
          answer:'Resposta A recebida',chat_id:33,sources:[],
          month_spend_estimate_usd:0
        })
      });
      await finished(page);
      assert.equal(await page.locator('#question').inputValue(),b);
      assert.equal(pending.length,1);
      assert.match(await page.locator('.msg.assistant').last().innerText(),/Resposta A recebida/);
    });
    await test('P1 drawer, menu and Android Back close only top layer',async(page,pending)=>{
      await page.locator('#openNav').click();
      assert.equal(await page.locator('#openNav').getAttribute('aria-expanded'),'true');
      await page.locator('#fileBtn').click();
      await poll(async()=>await page.locator('#fileDrawer').evaluate(el=>el.classList.contains('open')),
        'file drawer open');
      assert.equal(await page.locator('#fileDrawer').getAttribute('aria-modal'),'true');
      assert.equal(await page.evaluate(()=>window.novaHandleAndroidBack()),true);
      assert.equal(await page.locator('#fileDrawer').evaluate(el=>el.classList.contains('open')),false);
      await page.locator('#openNav').click();
      assert.equal(await page.evaluate(()=>window.novaHandleAndroidBack()),true);
      assert.equal(await page.locator('#openNav').getAttribute('aria-expanded'),'false');
      assert.equal(await page.evaluate(()=>window.novaHandleAndroidBack()),false);
      assert.equal(pending.length,0);
    });
    await test('P1 Escape closes open navigation and does not send',async(page,pending)=>{
      await page.locator('#openNav').click();
      await page.keyboard.press('Escape');
      assert.equal(await page.locator('#openNav').getAttribute('aria-expanded'),'false');
      assert.equal(pending.length,0);
    });
    await test('P1 navigation traps keyboard focus and sets inert state',async(page,pending)=>{
      await page.locator('#openNav').click();
      assert.equal(await page.locator('.app').evaluate(el=>el.inert),true);
      assert.equal(await page.locator('.app').getAttribute('aria-hidden'),'true');
      assert.equal(await page.locator('#navBackdrop').evaluate(el=>el.inert),false);
      assert.equal(await page.locator('#navBackdrop').getAttribute('aria-hidden'),'false');
      const lastFocusable=await page.evaluate(()=>{
        const menu=document.querySelector('#navBackdrop .navpanel');
        const nodes=[...menu.querySelectorAll(
          'button:not([disabled]),a[href],input:not([disabled]),select:not([disabled]),'+
          'textarea:not([disabled]),[tabindex]:not([tabindex="-1"])'
        )].filter(node=>!node.closest('[hidden]')&&node.getClientRects().length);
        return nodes[nodes.length-1].id;
      });
      assert.ok(lastFocusable,'expected a focusable navigation action');
      await page.locator('#'+lastFocusable).focus();
      await page.keyboard.press('Tab');
      assert.equal(await page.evaluate(()=>document.activeElement.id),'closeNav');
      await page.keyboard.press('Shift+Tab');
      assert.equal(await page.evaluate(()=>document.activeElement.id),lastFocusable);
      await page.locator('#closeNav').click();
      assert.equal(await page.locator('.app').evaluate(el=>el.inert),false);
      assert.equal(await page.locator('.app').getAttribute('aria-hidden'),'false');
      assert.equal(pending.length,0);
    });
    await test('P1 drawer focus traps Tab and returns to menu trigger',async(page,pending)=>{
      await page.locator('#openNav').click();
      await page.locator('#memoryBtn').click();
      assert.equal(await page.locator('#memoryDrawer').getAttribute('aria-hidden'),'false');
      assert.equal(await page.locator('#memoryDrawer').getAttribute('role'),'dialog');
      assert.equal(await page.locator('.app').evaluate(el=>el.inert),true);
      const focusInDrawer=await page.evaluate(()=>{
        const panel=document.getElementById('memoryDrawer');
        return panel.contains(document.activeElement);
      });
      assert.equal(focusInDrawer,true);
      await page.locator('#closeMemory').focus();
      await page.keyboard.press('Shift+Tab');
      assert.equal(await page.evaluate(()=>document.activeElement.closest('#memoryDrawer')!==null),true);
      await page.locator('#closeMemory').click();
      assert.equal(await page.locator('.app').evaluate(el=>el.inert),false);
      assert.equal(await page.evaluate(()=>document.activeElement.id),'openNav');
      assert.equal(pending.length,0);
    });
    await test('P1 pending request completion does not steal modal focus',async(page,pending)=>{
      await submit(page,pending,'A com painel de ficheiros');
      await page.locator('#openNav').click();
      await page.locator('#fileBtn').click();
      await poll(async()=>page.locator('#fileDrawer').evaluate(el=>el.classList.contains('open')),'file drawer');
      await pending[0].route.fulfill({
        status:200,contentType:'application/json',
        body:JSON.stringify({answer:'A concluída',chat_id:34,sources:[],month_spend_estimate_usd:0})
      });
      await finished(page);
      assert.equal(await page.locator('#fileDrawer').evaluate(el=>el.contains(document.activeElement)),true);
      assert.equal(await page.locator('.app').evaluate(el=>el.inert),true);
      assert.equal(pending.length,1);
    });
    await test('P1 mobile multiline Enter never sends without Send click',async(page,pending)=>{
      await page.locator('#question').fill('Linha um');
      await page.locator('#question').focus();
      await page.keyboard.press('Enter');
      assert.equal(await page.locator('#question').inputValue(),'Linha um\n');
      assert.equal(pending.length,0);
    });
    await test('P1 Back closes tools layer before finishing Activity',async(page,pending)=>{
      await page.locator('#toolsToggle').click();
      assert.equal(await page.locator('#toolsPanel').isVisible(),true);
      assert.equal(await page.evaluate(()=>window.novaHandleAndroidBack()),true);
      assert.equal(await page.locator('#toolsPanel').isVisible(),false);
      assert.equal(await page.evaluate(()=>document.activeElement.id),'toolsToggle');
      assert.equal(await page.evaluate(()=>window.novaHandleAndroidBack()),false);
      assert.equal(pending.length,0);
    });
    await test('P2 provider timeout notice has one billing warning and no double period',async(page,pending)=>{
      const draft='  texto B\n  ainda aqui  ';
      await submit(page,pending,'Mensagem A');
      await page.locator('#question').fill(draft);
      await pending[0].route.fulfill({
        status:503,contentType:'application/json',
        body:JSON.stringify({error:'Falha de rede/timeout. Uma tentativa pode ter sido cobrada; confirma em OpenRouter Activity.'})
      });
      await finished(page);
      const warning=await page.locator('.msg.system').last().innerText();
      assert.match(warning,/Não foi possível confirmar o resultado deste envio/);
      assert.equal((warning.match(/\bcobrad[ao]s?\b/gi)||[]).length,1);
      assert.doesNotMatch(warning,/Activity\s*\.\./);
      assert.equal((warning.match(/A NOVA não repetiu o pedido/g)||[]).length,1);
      assert.equal(await page.locator('#question').inputValue(),draft);
      assert.equal(pending.length,1);
    });
    await test('P2 generic transport timeout still warns about unknown outcome',async(page,pending)=>{
      await submit(page,pending,'Mensagem perdida');
      await pending[0].route.abort('timedout');
      await finished(page);
      const warning=await page.locator('.msg.system').last().innerText();
      assert.match(warning,/Não foi possível confirmar o resultado deste envio/);
      assert.match(warning,/pode ter sido processada e cobrada|pode ter sido cobrada/i);
      assert.equal(pending.length,1);
    });
    await test('P2 inline math handles simple superscripts and two math delimiters',async(page,pending)=>{
      await page.evaluate(()=>{
        const slash=String.fromCharCode(92);
        message('assistant','5 ao quadrado ($5^2$) é 25. E x elevado a doze: $x^{12}$.');
        message('assistant','Também suporta '+slash+'(x^2'+slash+') em texto.');
      });
      const first=page.locator('.msg.assistant').first().locator('.message-content');
      assert.equal(await first.locator('sup').count(),2);
      assert.deepEqual(await first.locator('sup').allTextContents(),['2','12']);
      assert.doesNotMatch(await first.innerText(),/\$5\^2\$/);
      const second=page.locator('.msg.assistant').last().locator('.message-content');
      assert.equal(await second.locator('sup').count(),1);
      assert.doesNotMatch(await second.innerText(),/\\\(/);
      assert.equal(pending.length,0);
    });
    await test('P2 math keeps currency, inline code and unsafe HTML as text',async(page,pending)=>{
      await page.evaluate(()=>{
        const tick=String.fromCharCode(96);
        message('assistant','Custo $5 por mês; exemplo de código: '+tick+'$5^2$'+tick+'; texto HTML: <img src=x onerror=alert(1)>');
      });
      const body=page.locator('.msg.assistant').last().locator('.message-content');
      assert.match(await body.innerText(),/\$5 por mês/);
      assert.equal(await body.locator('code').innerText(),'$5^2$');
      assert.equal(await body.locator('img').count(),0);
      assert.equal(pending.length,0);
    });
  } finally {
    await browser.close();
    server.close();
  }
  console.log('Browser behavior: ' + passed + ' passed / ' + failed + ' failed');
  if (failed>0) process.exitCode=1;
})().catch(e=>{console.error(e.stack||e);process.exitCode=1;server.close()});
