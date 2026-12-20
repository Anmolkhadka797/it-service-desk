import { demoApi } from './demo'
import type { Article, Asset, AuditEvent, NewArticle, NewAsset, NewTicket, NewUser, Ticket, TicketUpdate, User } from './types'

export const DEMO=import.meta.env.VITE_DEMO==='true'
const KEY='deskops-session'
export class ApiError extends Error {constructor(public status:number,message:string){super(message)}}
async function request<T>(path:string, options:RequestInit={}):Promise<T>{
  const token=sessionStorage.getItem(KEY)
  const response=await fetch('/api'+path,{...options,headers:{'Content-Type':'application/json',...(token?{'Authorization':'Bearer '+token}:{}),...options.headers}})
  const result=await response.json().catch(()=>({detail:'Response could not be read.'}))
  if(!response.ok){
    const detail=typeof result.detail==='string'?result.detail:Array.isArray(result.detail)?result.detail.map((x:{msg:string})=>x.msg).join('; '):'Request failed.'
    if(response.status===401)sessionStorage.removeItem(KEY)
    throw new ApiError(response.status,detail)
  }
  return result as T
}
const post=(payload:unknown)=>({method:'POST',body:JSON.stringify(payload)})
const patch=(payload:unknown)=>({method:'PATCH',body:JSON.stringify(payload)})
const realApi={
  me:()=>request<User>('/auth/me'),
  async login(email:string,password:string){const result=await request<{token:string;user:User}>('/auth/login',post({email,password}));sessionStorage.setItem(KEY,result.token);return result.user},
  async logout(){try{await request('/auth/logout',post({}))}finally{sessionStorage.removeItem(KEY)}},
  tickets:()=>request<Ticket[]>('/tickets'),
  ticket:(id:number)=>request<Ticket>('/tickets/'+id),
  createTicket:(payload:NewTicket)=>request<Ticket>('/tickets',post(payload)),
  updateTicket:(id:number,payload:TicketUpdate)=>request<Ticket>('/tickets/'+id,patch(payload)),
  comment:(id:number,body:string)=>request<Ticket>('/tickets/'+id+'/comments',post({body})),
  users:()=>request<User[]>('/users'),
  createUser:(payload:NewUser)=>request<User>('/users',post(payload)),
  assets:()=>request<Asset[]>('/assets'),
  createAsset:(payload:NewAsset)=>request<Asset>('/assets',post(payload)),
  updateAsset:(id:number,payload:Partial<Pick<Asset,'location'|'status'>>)=>request<Asset>('/assets/'+id,patch(payload)),
  articles:()=>request<Article[]>('/articles'),
  createArticle:(payload:NewArticle)=>request<Article>('/articles',post(payload)),
  audit:()=>request<AuditEvent[]>('/audit'),
}
export const api=DEMO?demoApi:realApi
export const switchDemoRole=demoApi.switchRole
export const resetDemo=demoApi.reset
