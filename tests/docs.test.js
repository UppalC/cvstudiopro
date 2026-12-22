'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs');
const path = require('path');
const root = path.join(__dirname, '..');
const read = f => fs.readFileSync(path.join(root, f), 'utf8');
const app = read('js/app.js');

test('every button name quoted in the guide exists in the builder code', () => {
  const guide = read('guide.html');
  const names = [...guide.matchAll(/<b>([^<]+)<\/b>/g)].map(m => m[1].replace(/&amp;/g, '&'));
  const uiNames = names.filter(n => /^(See an example first|Start with my own details|Import old resume text|Download PDF|Word \(editable\)|Word \(exact design\)|Change Template Anytime|Start order|I have paid|Submit Order Online|I have a code)/.test(n));
  assert.ok(uiNames.length >= 9, 'guide should name the real buttons, found ' + uiNames.length);
  for (const n of uiNames) assert.ok(app.includes(n.replace(' (3 easy steps)', '').replace(/ \/ Next$/, '')), 'button not in app.js: ' + n);
});

test('guide no longer mentions buttons that were removed', () => {
  const guide = read('guide.html');
  for (const old of ['Fill Full Demo CV', 'Start From Scratch', 'Order / Payment Options', 'Print / Save PDF']) assert.ok(!guide.includes(old), old);
});

test('legal pages have a Last updated date and the cookie policy mentions the saved site files', () => {
  for (const f of ['privacy.html', 'terms.html', 'refund.html', 'cookies.html']) assert.ok(/Last updated: \d{1,2} [A-Z][a-z]+ 20\d\d/.test(read(f)), f);
  assert.ok(/cache storage/.test(read('cookies.html')));
  assert.ok(/saved copies of our own site files/.test(read('privacy.html')));
});

test('template count in descriptions matches the real number of templates', () => {
  const real = (app.match(/\{id:'t\d+'/g) || []).length || null;
  for (const f of ['index.html', 'about.html', 'builder.html', 'templates.html']) assert.ok(!read(f).includes('60+'), f + ' still says 60+');
  if (real) assert.strictEqual(real, 70);
});

test('guide explains how to add the site to the phone home screen', () => {
  const g = read('guide.html');
  assert.ok(/Add to Home screen/.test(g) && /Add to Home Screen/.test(g) && /Install app/.test(g));
});

test('terms say how offers work (Premium only, price at checkout) and the date is current', () => {
  const s = read('terms.html');
  assert.ok(/offer applies to the Premium CV price only/.test(s) && /price shown at checkout/.test(s));
  assert.ok(s.includes('Last updated: 30 November 2026'));
});

test('claims window and record keeping are stated consistently (30 days, 36 months)', () => {
  const r = read('refund.html'), p = read('privacy.html'), t = read('terms.html');
  assert.ok(/within 30 days of the date we email your access code/.test(r) && /does not take away any right you have under the law/.test(r));
  assert.ok(/up to 36 months/.test(p) && /transaction record without your name/.test(p) && !/up to 12 months/.test(p));
  assert.ok(/must be reported within 30 days/.test(t));
  for (const s of [r, t]) assert.ok(s.includes('Last updated: 30 November 2026'));
  assert.ok(p.includes('Last updated: 22 December 2026') && /Cloudflare Turnstile/.test(p), 'privacy page: new date and Turnstile mentioned (Batch 95)');
  assert.ok(/Cloudflare Turnstile/.test(read('cookies.html')));
  const code = fs.readFileSync(path.join(root, 'apps-script/Code.gs'), 'utf8');
  assert.ok(/CLAIM_DAYS = 30/.test(code) && /RETENTION_MONTHS = 36/.test(code), 'Code.gs uses the same numbers as the public pages');
});

test('one complaint deadline everywhere: 30 days (old 7-day request limit is gone)', () => {
  const r = read('refund.html');
  assert.ok(!/within 7 days of your payment/.test(r), 'refund policy must not contradict itself');
  assert.ok(/<h2>6\. How to request a refund<\/h2><p>Contact us as soon as you can, and within 30 days/.test(r));
  for (const f of ['refund.html', 'pricing.html', 'guide.html', 'terms.html']) assert.ok(/30 days/.test(read(f)), f + ' mentions the 30-day limit');
});

test('guide, privacy and pricing describe the order exactly as the code works', () => {
  const g = read('guide.html'), p = read('privacy.html'), pr = read('pricing.html');
  assert.ok(!/Your CV details go with the order, so you do not type/.test(g));
  assert.ok(/If you send the order on WhatsApp, your CV details go with it too/.test(g));
  assert.ok(/we do not receive your CV text/.test(p) && !/chosen template, notes, your CV text/.test(p));
  assert.ok(/by email or WhatsApp/.test(pr) && /on WhatsApp if you did not give an email/.test(pr));
  const app = fs.readFileSync(path.join(root, 'js/app.js'), 'utf8');
  assert.ok(!/cvText|resumeText|cvData\s*:/.test(app.slice(app.indexOf("action:'submitOrder'"), app.indexOf("action:'submitOrder'") + 400)), 'online order does not send CV text');
});

test('privacy and cookies mention the guide video provider and that it loads only after play; no "Google Workspace" claim', () => {
  const p = read('privacy.html'), c = read('cookies.html');
  assert.ok(/YouTube or Google Drive/.test(p) && /after you press play/.test(p) && !/Google Workspace/.test(p));
  assert.ok(/nothing is loaded from that provider until you press play/.test(c));
  assert.ok(/normally within 3 months after the 36 months end/.test(p));
});

test('terms state currency, the one-device rule and what happens when browser data is cleared', () => {
  const t = read('terms.html');
  assert.ok(/Pakistani rupees/.test(t) && /works on one device and browser/.test(t) && /clear your browser data/.test(t));
});

test('video embed never loads a third-party iframe before the visitor presses play', () => {
  const s = fs.readFileSync(path.join(root, 'js/site-config.js'), 'utf8');
  const fn = s.slice(s.indexOf('function video(u)'), s.indexOf('function apply('));
  assert.ok(/demo-play/.test(fn) && /addEventListener\('click'/.test(fn));
  assert.ok(fn.indexOf("createElement('iframe')") > fn.indexOf("addEventListener('click'"), 'iframe is created inside the click handler');
});
