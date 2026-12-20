export type Role = 'employee' | 'technician' | 'admin'
export type Priority = 'low' | 'normal' | 'high' | 'urgent'
export type Status = 'open' | 'in_progress' | 'waiting' | 'resolved' | 'closed'
export type Category = 'hardware' | 'software' | 'network' | 'access' | 'other'
export type AssetStatus = 'available' | 'deployed' | 'maintenance' | 'retired'
export type AssetType = 'laptop' | 'desktop' | 'monitor' | 'printer' | 'network' | 'other'

export interface Person { id: number; name: string }
export interface User extends Person { role: Role; email: string }
export interface Comment { id: number; author: Person; body: string; created_at: number }
export interface Ticket {
  id: number; subject: string; description: string; category: Category; priority: Priority; status: Status;
  requester: Person; assignee: Person | null; asset_id: number | null; created_at: number; updated_at: number;
  due_at: number; resolved_at: number | null; comments?: Comment[]
}
export interface Asset { id: number; tag: string; name: string; type: AssetType; location: string; status: AssetStatus; created_at: number; updated_at: number }
export interface Article { id: number; title: string; category: Category; body: string; author: Person; updated_at: number }
export interface AuditEvent { id: number; actor: Person; entity: string; entity_id: number; action: string; detail: string; created_at: number }
export interface NewTicket { subject: string; description: string; category: Category; priority: Priority; asset_id?: number }
export interface TicketUpdate { status?: Status; priority?: Priority; assignee_id?: number | null }
export interface NewAsset { tag: string; name: string; type: AssetType; location: string; status: AssetStatus }
export interface NewArticle { title: string; category: Category; body: string }
export interface NewUser { name: string; email: string; role: Role; password: string }

export const labels = {
  low: 'Low', normal: 'Normal', high: 'High', urgent: 'Urgent',
  open: 'Open', in_progress: 'In progress', waiting: 'Waiting', resolved: 'Resolved', closed: 'Closed',
  hardware: 'Hardware', software: 'Software', network: 'Network', access: 'Access', other: 'Other',
  available: 'Available', deployed: 'Deployed', maintenance: 'Maintenance', retired: 'Retired',
  laptop: 'Laptop', desktop: 'Desktop', monitor: 'Monitor', printer: 'Printer',
  employee: 'Employee', technician: 'Technician', admin: 'Administrator',
}
export const priorities: Priority[] = ['urgent', 'high', 'normal', 'low']
export const statuses: Status[] = ['open', 'in_progress', 'waiting', 'resolved', 'closed']
export const categories: Category[] = ['hardware','software','network','access','other']
export const assetStatuses: AssetStatus[] = ['available','deployed','maintenance','retired']
export const assetTypes: AssetType[] = ['laptop','desktop','monitor','printer','network','other']
export const roles: Role[] = ['employee','technician','admin']
export const transitions: Record<Status,Status[]> = {
  open: ['open','in_progress','waiting','resolved'],
  in_progress: ['in_progress','open','waiting','resolved'],
  waiting: ['waiting','open','in_progress','resolved'],
  resolved: ['resolved','in_progress','closed'],
  closed: ['closed'],
}
export const slaHours: Record<Priority,number> = { urgent: 4, high: 12, normal: 48, low: 120 }
export const isStaff = (user: User) => user.role !== 'employee'
export const active = (t: Ticket) => !['resolved','closed'].includes(t.status)
export const overdue = (t: Ticket) => active(t) && t.due_at < Date.now() / 1000
export const ticketNumber = (id: number) => 'INC-' + String(id).padStart(4,'0')
export const date = (seconds: number) => new Date(seconds*1000).toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'})
export const dateTime = (seconds: number) => new Date(seconds*1000).toLocaleString('en-US',{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})
