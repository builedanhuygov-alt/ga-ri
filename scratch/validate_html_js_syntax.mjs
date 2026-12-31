import fs from 'fs';
import cp from 'child_process';

function checkHtml(file) {
  console.log(`=== Checking ${file} ===`);
  const content = fs.readFileSync(file, 'utf-8');
  const regex = /<script\b([^>]*)>([\s\S]*?)<\/script>/gi;
  let match;
  let count = 0;
  while ((match = regex.exec(content)) !== null) {
    count++;
    const attrs = match[1];
    const code = match[2];
    if (!code.trim()) continue;
    const isModule = attrs.includes('module');
    const tmpFile = `scratch/_tmp_check_${count}${isModule ? '.mjs' : '.js'}`;
    fs.writeFileSync(tmpFile, code, 'utf-8');
    try {
      cp.execSync(`node --check ${tmpFile}`, { stdio: 'pipe' });
      console.log(`  [PASS] Block #${count} (${isModule ? 'ES Module' : 'Classic Script'}) syntax OK`);
    } catch (e) {
      console.error(`  [FAIL] Block #${count} (${isModule ? 'ES Module' : 'Classic Script'}) syntax ERROR:`);
      console.error(e.stderr ? e.stderr.toString() : e.message);
      process.exit(1);
    } finally {
      try { fs.unlinkSync(tmpFile); } catch(_) {}
    }
  }
}

function checkGateway(file) {
  console.log(`=== Checking Gateway ${file} ===`);
  try {
    cp.execSync(`node --check ${file}`, { stdio: 'pipe' });
    console.log(`  [PASS] ${file} syntax OK`);
  } catch (e) {
    console.error(`  [FAIL] ${file} syntax ERROR:`);
    console.error(e.stderr ? e.stderr.toString() : e.message);
    process.exit(1);
  }
}

checkHtml('frontend2/index.html');
checkHtml('frontend2/predict.html');
checkGateway('api/[...path].js');
checkGateway('frontend2/api/[...path].js');
console.log('\nAll HTML script blocks and Gateway JS files syntax validated successfully!');
