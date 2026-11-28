// Optional development check: Playwright + Chromium, only loopback requests.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const assert = require('assert');

(async () => {
  const origin = process.env.NOVA_TEST_URL || 'http://127.0.0.1:18765';
  const url = new URL(origin);
  assert.equal(url.hostname, '127.0.0.1');
  const browser = await chromium.launch({ executablePath: '/usr/bin/chromium', headless: true,
    args: ['--no-sandbox', '--disable-background-networking', '--disable-component-update', '--disable-sync'] });
  const context = await browser.newContext({ viewport: { width: 412, height: 915 }, acceptDownloads: true });
  const errors = [];
  const checks = [];
  try {
    await context.route('**/*', route => new URL(route.request().url()).origin === url.origin ? route.continue() : route.abort());
    const page = await context.newPage();
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(origin);
    // Visual regression guard: the empty composer must not occupy half the screen.
    const composer = page.locator('.composer');
    const emptyHeight = await page.locator('#question').evaluate(e => e.getBoundingClientRect().height);
    const closedHeight = await composer.evaluate(e => e.getBoundingClientRect().height);
    assert(emptyHeight >= 36 && emptyHeight <= 64, 'Empty composer textarea too tall: ' + emptyHeight);
    assert(closedHeight <= 145, 'Collapsed composer too tall: ' + closedHeight);
    await page.locator('#question').fill('Linha 1\nLinha 2\nLinha 3\nLinha 4\nLinha 5');
    const multilineHeight = await page.locator('#question').evaluate(e => e.getBoundingClientRect().height);
    assert(multilineHeight > emptyHeight && multilineHeight <= 155,
      'Composer did not auto-grow within bounds: ' + multilineHeight);
    await page.locator('#question').fill('');
    await page.locator('#toolsToggle').click();
    assert(await page.locator('#toolsPanel').isVisible(), 'Tools popover did not open');
    assert(await page.locator('.tool-tests summary').isVisible(), 'Diagnostics must be collapsed in disclosure');
    assert(!(await page.locator('#searchTest').isVisible()), 'Diagnostics exposed by default');
    await page.locator('#toolsToggle').click();
    checks.push('compact_mobile_composer_and_tools');
    await page.locator('#openNav').click();
    await page.locator('#status').filter({ hasText: 'Falta chave' }).waitFor();
    assert(await page.locator('body').innerText().then(t => t.includes('NOVA AI')));
    checks.push('startup_and_state');
    let usageRequests = 0;
    await page.route('**/api/usage/limits', async route => {
      usageRequests++;
      await route.fulfill({status:200,contentType:'application/json',
        body:JSON.stringify({checked_at_utc:'2026-11-11T09:00:00+00:00',
          tavily:{status:'ok',account:{plan:'Researcher',used_credits:12,
            limit_credits:1000,remaining_credits:988,paygo_usage:0},
            key:{used_credits:12,limit_credits:null,remaining_credits:null}},
          openrouter:{status:'ok',key:{monthly_used_usd:0.20,
            spend_limit_usd:10,spend_remaining_usd:9.80,limit_reset:'monthly'},
            free_models:{used:2,limit:50,remaining:48}},
          local:{monthly_estimate_usd:0.18,internal_cap_usd:10},
          no_inference:true,no_search:true})});
    });
    assert.equal(usageRequests,0,'Usage should not be fetched when chat loads');
    await page.locator('#usageBtn').click();
    await page.locator('#tavilyUsage').filter({hasText:'988'}).waitFor();
    assert((await page.locator('#openrouterUsage').innerText()).includes('48'));
    assert((await page.locator('#localUsage').innerText()).includes('Estimativa mensal'));
    assert.equal(usageRequests,1,'One manual check should issue one provider-usage GET');
    await page.locator('#refreshUsage').click();
    await page.waitForFunction(() => document.getElementById('refreshUsage').disabled === false);
    assert.equal(usageRequests,2,'Manual refresh should be explicit');
    await page.locator('#closeUsage').click();
    await page.unroute('**/api/usage/limits');
    checks.push('usage_limits_on_demand_no_model_calls');
    let advisorRequests=0;
    await page.route('**/api/models/advice**', async route => {
      advisorRequests++;
      const query=new URL(route.request().url()).searchParams;
      const restricted=query.get('sensitive')==='true';
      const key=restricted?'economico':'free_nemotron';
      await route.fulfill({status:200,contentType:'application/json',
        body:JSON.stringify({catalog:{models:[
            {key:'economico',name:'Económico',model_id:'openai/gpt-oss-120b',free:false,
             description:'Opção de menor custo',configured_input_usd_per_million:0.03,configured_output_usd_per_million:0.17},
            {key:'free_nemotron',name:'Nemotron grátis',model_id:'nvidia/nemotron-3-ultra-550b-a55b:free',
             free:true,description:'Candidato gratuito',configured_input_usd_per_million:0,configured_output_usd_per_million:0}]},
          advice:{recommended_key:key,auto_switch:false,warning:restricted?'Informação privada: evitar modelo grátis':'Modelo gratuito sujeito a limites',
                  note:'Sugestão local; seleção explícita'}})});
    });
    assert.equal(advisorRequests,0);
    await page.locator('#openNav').click();
    await page.locator('#modelAdvisorBtn').click();
    await page.locator('#advisorTask').selectOption('programacao');
    await page.locator('#advisorPriority').selectOption('gratuito');
    await page.locator('#modelRecommend').click();
    await page.locator('#modelRecommendation').filter({hasText:'Nemotron grátis'}).waitFor();
    assert.equal(await page.locator('#model').inputValue(),'rapido',
       'Advisor cannot silently select a model');
    const compact = page.locator('#advisorCatalog details.model-compact');
    assert.equal(await compact.count(),2,'Compact catalog has the same model count');
    assert.equal(await compact.first().evaluate(e => e.open),false);
    await compact.first().locator('summary').click();
    assert.equal(await compact.first().evaluate(e => e.open),true);
    let liveChecks=0;
    await page.route('**/api/models/live?**', async route => {
      liveChecks++;
      await route.fulfill({status:200,contentType:'application/json',
        body:JSON.stringify({status:'catalog_listed',model_key:'economico',
          pricing:{input_usd_per_million:0.03,output_usd_per_million:0.17,request_usd:0},
          context_length:128000,checked_at_utc:'2026-11-11T09:00:00Z'})});
    });
    await compact.first().locator('button').click();
    await compact.first().filter({hasText:'128000 tokens'}).waitFor();
    assert.equal(liveChecks,1,'Catalog lookup requires manual click');
    await page.unroute('**/api/models/live?**');
    checks.push('compact_model_details_and_explicit_live_catalog');
    await page.locator('#advisorSensitive').check();
    assert.equal(await page.locator('#applyRecommendedModel').isDisabled(),true,
      'Changing sensitive filter must invalidate the stale free suggestion');
    await page.locator('#modelRecommend').click();
    await page.locator('#modelRecommendation').filter({hasText:'Económico'}).waitFor();
    await page.locator('#applyRecommendedModel').click();
    assert.equal(await page.locator('#model').inputValue(),'economico');
    assert.equal(await page.locator('#modelAdvisorDrawer').evaluate(e => e.classList.contains('open')),false);
    await page.unroute('**/api/models/advice**');
    checks.push('model_advisor_explicit_selection_sensitive_data_no_provider_call');
    await page.route('**/api/chat/export', async route => {
      await route.fulfill({status:200,contentType:'application/json',
        body:JSON.stringify({format:'nova-chat-export-v1',message_count:2,total_chat_rows:2,
          truncated:false,messages:[{role:'user',content:'Pergunta sintética'},
                                   {role:'assistant',content:'Resposta sintética'}]})});
    });
    page.once('dialog',dialog => dialog.accept());
    await page.locator('#openNav').click();
    const downloadPending = page.waitForEvent('download');
    await page.locator('#exportChatBtn').click();
    const download = await downloadPending;
    assert(download.suggestedFilename().startsWith('NOVA_conversa_'));
    await page.unroute('**/api/chat/export');
    checks.push('explicit_private_json_chat_export');
    await page.locator('#memoryBtn').click();
    await page.locator('#memoryBtn').click();
    await page.locator('#memoryText').fill('Memória sintética do teste de interface');
    await page.locator('#saveMemory').click();
    await page.locator('#memoryList').filter({ hasText: 'Memória sintética' }).waitFor();
    await page.locator('#closeMemory').click();
    checks.push('explicit_memory');
    await page.locator('#openNav').click();
    await page.locator('#fileBtn').click();
    await page.locator('#uploadFile').setInputFiles({ name: 'principles-of-modern-football-long-document-name-for-mobile-testing.py', mimeType: 'text/plain', buffer: Buffer.from('def add(a, b): return a + b\n') });
    await page.locator('#uploadBtn').click();
    await page.locator('#uploadStatus').filter({ hasText: 'Ficheiro importado' }).waitFor();
    assert((await page.locator('#filesList').innerText()).includes('principles-of-modern-football-long-document-name-for-mobile-testing.py'));
    for (const width of [360, 412]) {
      await page.setViewportSize({ width, height: 915 });
      const layout = await page.evaluate(() => {
        const drawer = document.querySelector('#fileDrawer .drawer');
        const label = document.querySelector('#filesList .entry > .row > label span');
        if (!drawer || !label) throw new Error('Missing file card label');
        const rect = label.getBoundingClientRect();
        return {
          viewport: window.innerWidth,
          drawerOverflow: drawer.scrollWidth - drawer.clientWidth,
          labelRight: rect.right,
          filenameBreak: getComputedStyle(label).overflowWrap
        };
      });
      assert.equal(layout.viewport, width);
      assert(layout.drawerOverflow <= 2, 'File drawer overflows horizontally: ' + JSON.stringify(layout));
      assert(layout.labelRight <= width + 2, 'File title escapes viewport: ' + JSON.stringify(layout));
      assert.equal(layout.filenameBreak, 'anywhere');
    }
    checks.push('mobile_long_filename_wrap');
    await page.setViewportSize({ width: 412, height: 915 });
    await page.locator('#closeFiles').click();
    checks.push('chunked_upload');
    await page.locator('#openNav').click();
    await page.locator('#labBtn').click();
    await page.getByRole('button', { name: 'Verificar projeto', exact: true }).first().click();
    await page.locator('#labAuditReport').filter({ hasText: 'Não foi executado' }).waitFor();
    assert(!(await page.locator('#labAuditReport').innerText()).includes('undefined'));
    await page.locator('#closeLab').click();
    checks.push('lab_static_audit');
    await page.locator('#openNav').click();
    await page.locator('#learningBtn').click();
    page.once('dialog', dialog => dialog.accept());
    await page.locator('#qualitySelftest').click();
    await page.locator('#closeLearning').click();
    checks.push('learning_panel');
    await page.evaluate(() => {
      const rendered=document.createElement('div'); rendered.append(novaMarkdown('<img src=x onerror=alert(1)> **seguro** [x](javascript:alert(1))'));
      document.body.append(rendered);
      if(rendered.querySelector('img,script,[onerror],a[href^="javascript:"]')) throw new Error('Unsafe Markdown');
      rendered.remove();
    });
    checks.push('safe_markdown');
    // A lost reply must not be represented as a confirmed failure or retried.
    let chatPosts = 0;
    await page.route('**/api/chat', async route => {
      chatPosts += 1;
      await route.abort('failed');
    });
    await page.locator('#question').fill('Pergunta sintética com resposta perdida');
    await page.locator('#send').click();
    const unknown = page.locator('.msg.system[data-chat-delivery-state="unknown"]').last();
    await unknown.waitFor();
    assert((await unknown.innerText()).includes('pode ter sido processada e cobrada'));
    assert.equal(chatPosts, 1);
    await unknown.getByRole('button', { name: /Consultar.*histórico/ }).click();
    await unknown.locator('[role="status"]').filter({ hasText: 'histórico' }).waitFor();
    assert.equal(chatPosts, 1, 'The read-only history check must not repeat POST /api/chat');
    checks.push('ambiguous_chat_no_paid_retry_and_readonly_history');
    await page.unroute('**/api/chat');

    // A confirmed HTTP response is a separate state; only simulate a receipt.
    await page.route('**/api/chat', async route => {
      chatPosts += 1;
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({
        answer: 'Resposta sintética confirmada', sources: [], chat_id: 123,
        quality: null, month_spend_estimate_usd: 0, cost_usd: 0
      }) });
    });
    await page.locator('#question').fill('Pergunta sintética confirmada');
    await page.locator('#send').click();
    const committed = page.locator('.msg.assistant[data-chat-delivery-state="committed"]').last();
    await committed.waitFor();
    assert((await committed.innerText()).includes('Resposta sintética confirmada'));
    assert.equal(chatPosts, 2, 'Only one explicit POST per question is allowed');
    checks.push('confirmed_chat_receipt');
    await page.unroute('**/api/chat');
    // No extra provider calls: all V4 UI checks use browser-local fixtures.
    await page.locator('#model').selectOption('free_auto');
    assert.equal(await page.locator('#freeModelNotice').evaluate(e => e.hidden), false);
    await page.locator('#model').selectOption('rapido');
    assert.equal(await page.locator('#freeModelNotice').evaluate(e => e.hidden), true);
    checks.push('free_model_selection_and_privacy');

    await page.evaluate(() => {
      message('assistant', 'Resposta factual sintética', [
        { title: 'Agência Espacial Europeia', url: 'https://www.esa.int', read_status: 'snippet_only' }
      ], { warnings: [], metrics: {pages_extracted: 0}, note: 'Teste sintético' }, 222);
    });
    const provenance = page.locator('.msg.assistant .provenance-disclosure').last();
    assert.equal(await provenance.evaluate(e => e.open), false);
    assert.equal(await provenance.locator('a').isVisible(), false);
    await provenance.locator('summary').click();
    assert.equal(await provenance.locator('a').isVisible(), true);
    assert((await provenance.innerText()).includes('Agência Espacial Europeia'));
    checks.push('optional_source_disclosure');

    await page.evaluate(() => {
      for (let i = 0; i < 30; i++) message('user', 'Mensagem de teste '+i+' '.repeat(100));
      const chat = document.getElementById('chat');
      chat.scrollTop = 0;
      chat.dispatchEvent(new Event('scroll'));
    });
    await page.locator('#jumpLatest').waitFor({ state: 'visible' });
    await page.locator('#jumpLatest').click();
    await page.waitForFunction(() => {
      const e=document.getElementById('chat');
      return e.scrollHeight-e.scrollTop-e.clientHeight<92;
    });
    checks.push('jump_to_latest_without_interrupting_reading');

    let releasePending;
    const pending = new Promise(resolve => { releasePending = resolve; });
    await page.route('**/api/chat', async route => {
      await pending;
      await route.fulfill({ status: 200, contentType: 'application/json',
        body: JSON.stringify({answer:'Resposta após processamento',sources:[],quality:null,
          chat_id:223,month_spend_estimate_usd:0,cost_usd:0}) });
    });
    await page.locator('#question').fill('Pergunta sintética lenta');
    await page.locator('#send').click();
    await page.locator('.message-processing').waitFor({ state: 'visible' });
    assert((await page.locator('.message-processing').innerText()).includes('A preparar a resposta'));
    releasePending();
    await page.locator('.msg.assistant[data-chat-delivery-state="committed"]').last().waitFor();
    await page.locator('.message-processing').waitFor({ state:'detached' });
    await page.unroute('**/api/chat');
    checks.push('processing_indicator_not_in_final_answer');

    await page.screenshot({ path: path.join(__dirname, '../reports/mobile-smoke.png'), fullPage: true });
    assert.deepEqual(errors, []);
    fs.writeFileSync(path.join(__dirname, '../reports/browser.json'), JSON.stringify({ ok: true, checks, page_errors: errors,
      viewport: { width: 412, height: 915 }, provider_calls: 0, external_requests: 'blocked', synthetic_data: true }, null, 2) + '\n');
    console.log(JSON.stringify({ ok: true, checks }));
  } finally { await context.close(); await browser.close(); }
})().catch(e => { console.error(e.stack); process.exitCode = 1; });
