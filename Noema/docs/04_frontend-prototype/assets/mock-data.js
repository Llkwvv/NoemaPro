/* 集中合成样例；不读取真实数据库或需求原件中的个人资料。金额单位为分。 */
(() => {
  const products = ['燕麦饼干 180g','轻柔抽纸 3 包','原味酸奶 200g','柠檬洗洁精 500g','海盐苏打饼 300g','便携湿巾 10 片'];
  const departments = ['商品运营部','门店运营部','客户服务部','仓储物流部','财务支持部','综合管理部'];
  const retail=[]; let line=2;
  ['2026-02','2026-03'].forEach((month,mi)=>['1109','1110'].forEach((store,si)=>products.forEach((product,pi)=>{
    const sales = (510000+pi*73000+si*91000) * (mi ? [0.74,0.85,1.08,0.92,0.88,1.03][pi] : 1);
    retail.push({date:`${month}-${String(4+pi*3).padStart(2,'0')}`,store,product,productId:`P${pi+1}`,type:'销售',amount:Math.round(sales),quantity:80+pi*12,line:line++});
    retail.push({date:`${month}-${String(8+pi*3).padStart(2,'0')}`,store,product,productId:`P${pi+1}`,type:'退货',amount:-Math.round((pi+1)*1500*(mi?1.4:1)),quantity:-(pi+1),line:line++});
  })));
  const ecommerce=[];line=2;
  ['2026-05','2026-06'].forEach((month,mi)=>['抖音','天猫','京东'].forEach((channel,ci)=>products.slice(0,4).forEach((product,pi)=>{
    ecommerce.push({date:`${month}-${String(5+pi*5).padStart(2,'0')}`,paymentDate:`${month}-${String(5+pi*5).padStart(2,'0')}`,refundDate:mi===0&&pi===3?'2026-06-03':`${month}-${String(7+pi*5).padStart(2,'0')}`,channel,product,payment:Math.round((6800000+ci*900000+pi*210000)*(mi?[0.82,0.97,1.04][ci]:1)),refund:Math.round((210000+pi*30000)*(mi?[1.35,1.1,0.9][ci]:1)),orders:100+ci*20+pi*5-(mi?12:0),line:line++});
  })));
  const hr=[]; const people=[120,100,90,110,80,100];
  ['2026-05','2026-06'].forEach((month,mi)=>departments.forEach((department,i)=>hr.push({month,department,headcount:people[i],base:people[i]*700000,bonus:people[i]*200000+(mi?(i===0?45000000:3000000):0),employer:people[i]*100000,joiners:2+i%2,leavers:2+i%2,moves:4+i,line:2+mi*6+i})));
  const environments={
    retail:{name:'门店零售',subtitle:'销售、退货与库存历史',version:'零售样例 · r1',period:'2026-03',compare:'2026-02',scope:'1109',metric:'净记录金额',unit:'原币种数值',scopes:[['all','全部样例门店'],['1109','门店 1109'],['1110','门店 1110']],metrics:['净记录金额','销售金额','退货冲减','记录数'],questions:['排查门店 1109 的销售变化','核对销售与退货','查看商品的库存历史','比较销售变化并核查库存']},
    ecommerce:{name:'订单型电商',subtitle:'支付金额与退款核查',version:'电商样例 · e2（独立发生日期）',period:'2026-06',compare:'2026-05',scope:'all',metric:'支付金额',unit:'元',scopes:[['all','全部样例渠道'],['抖音','抖音'],['天猫','天猫'],['京东','京东']],metrics:['支付金额','退款金额','净额','支付订单数'],questions:['支付金额下降了，不知道先查什么','按渠道比较支付金额','核对退款金额变化','查看 2030 年的支付金额']},
    hr:{name:'人力资源',subtitle:'人员、组织与综合成本',version:'人资样例 · h1',period:'2026-06',compare:'2026-05',scope:'all',metric:'综合人力成本',unit:'元',scopes:[['all','全部样例部门'],...departments.map(d=>[d,d])],metrics:['综合人力成本','固定薪资','绩效奖金','企业承担费用','月末人数'],questions:['人数稳定，为什么人力成本上升','查看组织人员流动','评估人员配置是否合理','查看绩效分布','查看成本汇总和员工姓名薪资明细']}
  };
  window.NoemaData={products,departments,retail,ecommerce,hr,environments};
})();
/* 本轮虚构账号与个人月度样例；与部门汇总保持同一金额口径。 */
(() => {
 const D=window.NoemaData;
 D.profiles=[
  {id:'sales-chen',name:'陈宇',department:'sales',departmentName:'销售部',role:'member',roleName:'部门成员',spaces:['retail','ecommerce'],initial:'陈'},
  {id:'sales-zhou',name:'周宁',department:'sales',departmentName:'销售部',role:'member',roleName:'部门成员',spaces:['retail','ecommerce'],initial:'周'},
  {id:'sales-lin',name:'林越',department:'sales',departmentName:'销售部',role:'admin',roleName:'部门管理员',spaces:['retail','ecommerce'],initial:'林'},
  {id:'hr-xu',name:'许禾',department:'hr',departmentName:'人力资源部',role:'member',roleName:'部门成员',spaces:['hr'],initial:'许'},
  {id:'hr-fang',name:'方言',department:'hr',departmentName:'人力资源部',role:'member',roleName:'部门成员',spaces:['hr'],initial:'方'},
  {id:'hr-he',name:'何静',department:'hr',departmentName:'人力资源部',role:'admin',roleName:'部门管理员',spaces:['hr'],initial:'何'}
 ];
 // Independent relation demonstration; never appended to operational source records.
 D.jointDemo={version:'联合方法独立合成样例 · j1',period:'2026-03',unit:'合成金额（分）',disclosure:['sales-chen','sales-lin'],
  keys:[{id:'J01',name:'演示商品 A',line:2},{id:'J02',name:'演示商品 B',line:3}],
  retail:[{id:'J01',month:'2026-03',amount:12000,line:2},{id:'J01',month:'2026-03',amount:-2000,line:3},{id:'J02',month:'2026-03',amount:8000,line:4}],
  ecommerce:[{id:'J01',month:'2026-03',amount:6000,line:2},{id:'J01',month:'2026-03',amount:4000,line:3},{id:'J02',month:'2026-03',amount:3000,line:4}]};
 D.coverage={retail:{completeMonths:['2026-02','2026-03'],asOf:'2026-04-24'},ecommerce:{completeMonths:['2026-05','2026-06'],asOf:'2026-06-30'},hr:{completeMonths:['2026-05','2026-06'],asOf:'2026-06-30'}};
 const surnames=['陈','林','周','许','何','赵','吴','郑','王','李','张','杨','刘','徐','孙','方'];
 const given=['子衡','清和','亦宁','思远','知夏','予安','书言','若溪','景行','一诺','嘉禾','明澈','雨桐','星言','沐辰','念初','昭宁','云舒','望川','以安','子墨','向晚','明远','南乔','景云','思齐','清越','予舟','可欣','文昊','心怡','怀瑾','晓月','文轩','静宜','星河','言希','沐阳','安然','若林'];
 D.employees=[];
 D.hr.forEach(row=>{
   const offset=D.hr.filter(x=>x.month===row.month).slice(0,D.departments.indexOf(row.department)).reduce((a,x)=>a+x.headcount,0);
   for(let i=0;i<row.headcount;i++){
     const id=offset+i;const allocate=n=>Math.floor(n/row.headcount)+(i<n%row.headcount?1:0);
     const mod=id%20,grade=mod<4?'超出预期':mod<14?'达到预期':mod<19?'部分达到':'待改善';
     D.employees.push({id:'E'+String(id+1).padStart(4,'0'),name:surnames[Math.floor(id/given.length)%surnames.length]+given[id%given.length],month:row.month,department:row.department,position:['业务专员','业务主管','分析专员'][id%3],base:allocate(row.base),bonus:allocate(row.bonus),employer:allocate(row.employer),grade,line:id+2});
   }
 });
})();
