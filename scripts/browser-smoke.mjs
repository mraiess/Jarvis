// Set PLAYWRIGHT_MODULE to an installed playwright module path if needed.
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const browser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH || undefined,headless:true,args:['--no-sandbox']});
try {
 const page = await browser.newPage({viewport:{width:1440,height:900}});
 await page.goto(process.env.JARVIS_URL || 'http://127.0.0.1:8000');
 await page.getByLabel('Owner password').fill(process.env.JARVIS_TEST_PASSWORD || 'local-test-only');
 await page.getByRole('button',{name:'Sign in'}).click();
 await page.getByRole('heading',{name:'Overview'}).waitFor();
 await page.getByRole('button',{name:'Tasks',exact:true}).click();
 await page.getByLabel('Reminder title').fill('Browser smoke');
 await page.getByLabel('Local date and time').fill('2035-01-01T09:00');
 await page.getByRole('button',{name:'Create reminder'}).click();
 await page.getByText('Browser smoke',{exact:true}).waitFor();
 await page.getByRole('button',{name:'Cancel',exact:true}).click();
 await page.getByText(/cancelled/).waitFor();
 await page.getByRole('button',{name:'Memory',exact:true}).click();
 await page.getByLabel('Subject').fill('Study');
 await page.getByLabel('Fact').fill('Math');
 await page.getByRole('button',{name:'Save memory'}).click();
 await page.getByText('Math',{exact:true}).waitFor();
 await page.getByRole('button',{name:'Forget'}).click();
 await page.setViewportSize({width:390,height:844});
 await page.getByRole('button',{name:'Chat',exact:true}).click();
 await page.getByLabel('Message').fill('Hello');
 await page.getByRole('button',{name:'Send',exact:true}).click();
 await page.getByText(/Mock mode/).waitFor();
 console.log('Browser smoke passed: login, task/cancel, memory/delete, mobile chat');
} finally {await browser.close();}
