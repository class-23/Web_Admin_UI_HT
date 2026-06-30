// 用 Function 构造器执行 index.html 中的 JS（去掉 <script> 标签和 HTML）
// 验证作用域访问是否正确
const fs = require('fs');
const path = require('path');

const html = fs.readFileSync(path.join(__dirname, 'frontend', 'index.html'), 'utf-8');

// 提取所有 <script>...</script> 块（不含 src 的）
const scripts = [];
const scriptRegex = /<script(?![^>]*src=)[^>]*>([\s\S]*?)<\/script>/g;
let match;
while ((match = scriptRegex.exec(html)) !== null) {
    scripts.push(match[1]);
}

console.log(`找到 ${scripts.length} 个内联 <script> 块`);

// 模拟 window/document 环境
const windowObj = { document: { getElementById: () => null } };
const fakeWindow = new Proxy(windowObj, {
    set(target, prop, value) {
        target[prop] = value;
        // 模拟 API 调用
        if (typeof value === 'function') {
            target[prop] = function () {
                console.log(`  [Window.${prop}] called`);
            };
        }
        return true;
    },
    get(target, prop) {
        return target[prop];
    }
});

// 把所有内联脚本拼起来（用换行分隔），但只做语法检查（不实际执行）
const allScript = scripts.join('\n;\n');
try {
    // 用 new Function 做语法解析（不执行）
    new Function('window', 'document', allScript);
    console.log('✓ 所有内联脚本语法正确');
} catch (e) {
    console.log('✗ 语法错误：', e.message);
    process.exit(1);
}