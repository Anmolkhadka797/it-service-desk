import { Asset, Article, AuditEvent, NewAsset, NewArticle, NewTicket, NewUser, Ticket, TicketUpdate, User, slaHours, transitions, isStaff } from './types'

const KEY = 'deskops-demo-v1'
const ROLE_KEY = 'deskops-demo-role'
const now = () => Math.floor(Date.now()/1000)
const users: User[] = [
  {id:1,name:'Jordan Lee',email:'admin@example.test',role:'admin'},
  {id:2,name:'Priya Patel',email:'technician@example.test',role:'technician'},
  {id:3,name:'Taylor Morgan',email:'employee@example.test',role:'employee'},
  {id:4,name:'Alex Chen',email:'alex@example.test',role:'employee'},
  {id:5,name:'Sam Rivera',email:'sam@example.test',role:'technician'},
]
type DemoData = { users: User[]; tickets: Ticket[]; assets: Asset[]; articles: Article[]; audit: AuditEvent[] }
const person = (u: User) => ({id:u.id,name:u.name})
const id = (items: {id:number}[]) => Math.max(0,...items.map(x=>x.id))+1
function seed(): DemoData {
  const at = now()
  const rows: [string,string,Ticket['category'],Ticket['priority'],Ticket['status'],number,number|null,number][] = [
    ['VPN connection fails','Connection drops when the employee signs in to the corporate VPN.','network','urgent','in_progress',3,2,6],
    ['Network printer offline','Main floor printer stopped responding to print requests.','hardware','high','open',4,null,3],
    ['New employee account access','Standard applications are required before onboarding.','access','normal','waiting',3,1,10],
    ['Laptop battery drains quickly','Battery runtime decreased after the last update.','hardware','normal','open',4,null,15],
    ['Spreadsheet application crashes','The application closes when opening a shared spreadsheet.','software','high','in_progress',3,2,7],
    ['Replace office display','A spare monitor is needed for a desk relocation.','hardware','low','resolved',4,5,26],
    ['Shared folder permission','Approved access request was completed.','access','normal','closed',3,1,48],
    ['Software update request','Install the approved update during the next maintenance window.','software','low','open',3,null,1],
    ['Wireless connection unstable','Intermittent connection in the training room.','network','high','waiting',4,5,17],
    ['Workstation keyboard replacement','A replacement keyboard has been installed.','hardware','low','resolved',4,2,35],
  ]
  const tickets = rows.map(([subject,description,category,priority,status,requesterId,assigneeId,hours],i):Ticket=>({
    id:1001+i,subject,description,category,priority,status,requester:person(users.find(u=>u.id===requesterId)!),
    assignee:assigneeId?person(users.find(u=>u.id===assigneeId)!):null,asset_id:null,
    created_at:at-hours*3600,updated_at:at-hours*3600+600,due_at:at-hours*3600+slaHours[priority]*3600,
    resolved_at:['resolved','closed'].includes(status)?at-hours*3600+3600:null,
    comments:assigneeId?[{id:1,author:person(users.find(u=>u.id===assigneeId)!),body:'Reviewed the request and recorded the next step.',created_at:at-hours*3600+600}]:[],
  }))
  const assetRows: [string,string,Asset['type'],string,Asset['status']][] = [
    ['LT-1042','Latitude workstation','laptop','Admin office','deployed'],
    ['PR-2008','Office network printer','printer','Main floor','maintenance'],
    ['SW-3011','Managed access switch','network','Server room','deployed'],
    ['MN-4002','27-inch display','monitor','Storage','available'],
    ['DT-1005','Training workstation','desktop','Training room','deployed'],
    ['LT-1043','Spare notebook','laptop','Storage','available'],
    ['PR-2020','Legacy printer','printer','Storage','retired'],
  ]
  const assets = assetRows.map(([tag,name,type,location,status],i):Asset=>({id:i+1,tag,name,type,location,status,created_at:at-86400*30,updated_at:at-3600}))
  const articles: Article[] = [
    {id:1,title:'Troubleshoot a network printer',category:'hardware',body:'Confirm the printer is powered on. Verify the correct queue is selected. Check the local connection. Escalate if other users report the same issue.',author:person(users[1]),updated_at:at-7200},
    {id:2,title:'Request access to an application',category:'access',body:'Identify the application and required role. Include a business justification. Submit a ticket for review; never include your password.',author:person(users[0]),updated_at:at-86400},
    {id:3,title:'Collect VPN troubleshooting details',category:'network',body:'Record the error message and failure time. Verify your Internet connection. Do not capture credentials. Escalate with the documented symptoms.',author:person(users[1]),updated_at:at-90000},
    {id:4,title:'Report a software problem',category:'software',body:'Record the application name, version, error, and steps that reproduce the problem. Save your work before restarting.',author:person(users[4]),updated_at:at-130000},
  ]
  const audit = tickets.slice(0,6).map((t,i):AuditEvent=>({id:i+1,actor:t.assignee||t.requester,entity:'ticket',entity_id:t.id,action:t.assignee?'updated':'created',detail:t.assignee?'Reviewed ticket and assigned next step.':'Opened ticket.',created_at:t.updated_at}))
  return {users:structuredClone(users), tickets, assets, articles, audit}
}
function load(): DemoData {
  try { const raw=localStorage.getItem(KEY); if(raw) {const data=JSON.parse(raw) as DemoData;if(Array.isArray(data.tickets)&&Array.isArray(data.users)&&Array.isArray(data.assets)&&Array.isArray(data.articles)&&Array.isArray(data.audit)) return data} } catch { /* reset malformed demo state */ }
  const data=seed();save(data);return data
}
function save(data:DemoData) { try{localStorage.setItem(KEY,JSON.stringify(data))}catch{throw new Error('Browser storage is unavailable. Enable local storage to try the demo.')} }
function current(data=load()) { const userId=Number(sessionStorage.getItem(ROLE_KEY)||1);return data.users.find(u=>u.id===userId)||data.users[0] }
function staff(data:DemoData){const user=current(data); if(!isStaff(user))throw new Error('Technician or administrator access required.');return user}
function visible(data:DemoData, ticket:Ticket){const u=current(data);return isStaff(u)||ticket.requester.id===u.id}
function find(data:DemoData,ticketId:number) {const t=data.tickets.find(x=>x.id===ticketId);if(!t||!visible(data,t))throw new Error('Ticket not found.');return t}
function log(data:DemoData,user:User,entity:string,entityId:number,action:string,detail:string){
  data.audit.push({id:id(data.audit),actor:person(user),entity,entity_id:entityId,action,detail,created_at:now()})
}
export const demoApi = {
  async me(){return current()},
  async login(_email:string,_password:string){return current()},
  async logout(){sessionStorage.removeItem(ROLE_KEY)},
  async switchRole(role:User['role']){const data=load();const user=data.users.find(u=>u.role===role)!;sessionStorage.setItem(ROLE_KEY,String(user.id));return user},
  async reset(){localStorage.removeItem(KEY);sessionStorage.removeItem(ROLE_KEY);return current()},
  async tickets(){const data=load();return data.tickets.filter(t=>visible(data,t)).sort((a,b)=>b.updated_at-a.updated_at)},
  async ticket(ticketId:number){return find(load(),ticketId)},
  async createTicket(payload:NewTicket){
    const data=load(),user=current(data),at=now()
    if(payload.asset_id && !isStaff(user))throw new Error('Only staff can link an asset.')
    const t:Ticket={...payload,id:id(data.tickets),status:'open',requester:person(user),assignee:null,asset_id:payload.asset_id||null,
      created_at:at,updated_at:at,due_at:at+slaHours[payload.priority]*3600,resolved_at:null,comments:[]}
    data.tickets.push(t);log(data,user,'ticket',t.id,'created','Opened ticket.');save(data);return t
  },
  async updateTicket(ticketId:number,payload:TicketUpdate){
    const data=load(),user=staff(data),t=find(data,ticketId),changes:string[]=[]
    if(payload.status&&payload.status!==t.status){if(!transitions[t.status].includes(payload.status))throw new Error('Invalid status transition.')
      changes.push('Status: '+t.status+' → '+payload.status);t.status=payload.status
      if(t.status==='resolved')t.resolved_at=now();else if(t.status!=='closed')t.resolved_at=null
    }
    if(payload.priority&&payload.priority!==t.priority){changes.push('Priority: '+t.priority+' → '+payload.priority);t.priority=payload.priority;t.due_at=t.created_at+slaHours[t.priority]*3600}
    if('assignee_id' in payload){const u=data.users.find(x=>x.id===payload.assignee_id)
      if(payload.assignee_id&&(!u||!isStaff(u)))throw new Error('Assign to a technician or administrator.')
      if(t.assignee?.id!==u?.id){t.assignee=u?person(u):null;changes.push('Assigned to '+(u?.name||'unassigned'))}
    }
    if(changes.length){t.updated_at=now();log(data,user,'ticket',t.id,'updated',changes.join('; '));save(data)}return t
  },
  async comment(ticketId:number,body:string){const data=load(),u=current(data),t=find(data,ticketId)
    if(t.status==='closed')throw new Error('Closed tickets do not accept comments.')
    t.comments||=[];t.comments.push({id:id(t.comments),author:person(u),body,created_at:now()});t.updated_at=now();log(data,u,'ticket',t.id,'commented','Added a conversation comment.');save(data);return t
  },
  async users(){const data=load();staff(data);return data.users},
  async createUser(payload:NewUser){const data=load(),u=current(data)
    if(u.role!=='admin')throw new Error('Administrator access required.')
    if(data.users.some(x=>x.email===payload.email.toLowerCase()))throw new Error('Email already registered.')
    const item={id:id(data.users),name:payload.name,email:payload.email.toLowerCase(),role:payload.role};data.users.push(item);log(data,u,'user',item.id,'created','Added '+item.role+' account.');save(data);return item
  },
  async assets(){const data=load();staff(data);return data.assets},
  async createAsset(payload:NewAsset){const data=load(),u=staff(data)
    if(data.assets.some(a=>a.tag===payload.tag.toUpperCase()))throw new Error('Asset tag already exists.')
    const a={...payload,tag:payload.tag.toUpperCase(),id:id(data.assets),created_at:now(),updated_at:now()};data.assets.push(a);log(data,u,'asset',a.id,'created','Registered asset '+a.tag+'.');save(data);return a
  },
  async updateAsset(assetId:number,payload:Partial<Pick<Asset,'location'|'status'>>){const data=load(),u=staff(data);const a=data.assets.find(x=>x.id===assetId);if(!a)throw new Error('Asset not found.')
    Object.assign(a,payload,{updated_at:now()});log(data,u,'asset',a.id,'updated','Updated '+a.tag+'.');save(data);return a
  },
  async articles(){return load().articles},
  async createArticle(payload:NewArticle){const data=load(),u=staff(data);const a={...payload,id:id(data.articles),author:person(u),updated_at:now()};data.articles.push(a);log(data,u,'article',a.id,'created','Published a knowledge-base article.');save(data);return a},
  async audit(){const data=load();staff(data);return data.audit.sort((a,b)=>b.created_at-a.created_at||b.id-a.id).slice(0,200)},
}
