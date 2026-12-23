import { Cloud, Facebook, Instagram, Link2, Music2, Radio, Twitch, Youtube } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { Plataforma } from '../api/types'

export function detectarPlataforma(url: string): Plataforma | null {
  const u = url.trim().toLowerCase()
  if (!u) return null
  if (/(^|\.|\/\/)(youtube\.com|youtu\.be)/.test(u)) return 'youtube'
  if (u.includes('tiktok.com')) return 'tiktok'
  if (u.includes('instagram.com')) return 'instagram'
  if (u.includes('twitch.tv')) return 'twitch'
  if (u.includes('kick.com')) return 'kick'
  if (/^https?:\/\/([a-z0-9-]+\.)*(facebook\.com|fb\.watch|fb\.com)(\/|$)/.test(u)) return 'facebook'
  if (u.includes('drive.google.com') || u.includes('docs.google.com')) return 'drive'
  if (/^https?:\/\/\S+\.\S+/.test(u)) return 'outro'
  return null
}

export const PLATAFORMA: Record<Plataforma, { nome: string; icone: LucideIcon; cor: string }> = {
  youtube: { nome: 'YouTube', icone: Youtube, cor: '#FF4E45' },
  tiktok: { nome: 'TikTok', icone: Music2, cor: '#25F4EE' },
  instagram: { nome: 'Instagram', icone: Instagram, cor: '#E1306C' },
  twitch: { nome: 'Twitch', icone: Twitch, cor: '#A970FF' },
  kick: { nome: 'Kick', icone: Radio, cor: '#53FC18' },
  facebook: { nome: 'Facebook', icone: Facebook, cor: '#4C8BF5' },
  drive: { nome: 'Google Drive', icone: Cloud, cor: '#4C8BF5' },
  outro: { nome: 'Link', icone: Link2, cor: '#A3A5B8' },
}

export const ehLink = (s: string) => /^https?:\/\//i.test(s.trim())
