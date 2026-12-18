const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync(__dirname+'/finder.js','utf8');
const data=JSON.parse(fs.readFileSync(__dirname+'/data/resources.json','utf8'));
class FixedDate extends Date {constructor(...args){super(...(args.length?args:['2026-12-18T12:00:00+08:00']));}static now(){return new Date('2026-12-18T12:00:00+08:00').valueOf();}}
const c=vm.createContext({window:{RESOURCE_SNAPSHOT:data},document:{getElementById:()=>({value:'cost'})},Intl,Date:FixedDate});
vm.runInContext(source.slice(0,source.indexOf('function districts()')),c);const run=s=>vm.runInContext(s,c);
assert.equal(data.providers.items.length,167);assert.equal(run('slotState(3)'),'跨年度請洽機構');assert.equal(run('available({slots:[0,0,0,99]}).length'),0);
assert.equal(run("feeInfo('掛號費50元').amount"),50);assert.equal(run("feeInfo('').amount"),null);
run("data.providers.fetchedAt='2026-12-01T00:00:00+08:00'");assert.equal(run('available({slots:[99,99,99,99]}).length'),0);assert(run('weekCards({slots:[99,99,99,99]})').includes('待更新'));assert(!run('weekCards({slots:[99,99,99,99]})').includes('<strong>99</strong>'));
const current=data.activities.items.filter(x=>x.end&&x.end.slice(0,10)>='2026-12-18');assert.equal(current.length,3);assert.equal(current.filter(x=>x.fee==='免費').length,1);assert(current.find(x=>x.start.startsWith('2026-12-26')).registrationNote.includes('12 對'));
assert(run("activityCard({title:'old',start:'2026-10-01',end:'2026-10-01',fee:'免費'})").includes('活動已結束'));
const snapshot=fs.readFileSync(__dirname+'/data/snapshot.js','utf8');assert.deepStrictEqual(JSON.parse(snapshot.replace('window.RESOURCE_SNAPSHOT=','').slice(0,-1)),JSON.parse(fs.readFileSync(__dirname+'/data/resources.json','utf8')));console.log('13 checks passed');
