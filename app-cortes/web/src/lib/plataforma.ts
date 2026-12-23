import { Cloud, Facebook, Instagram, Link2, Music2, Radio, Twitch, Youtube } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { Plataforma } from '../api/types'
import { cor } from './tema'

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
  youtube: { nome: 'YouTube', icone: Youtube, cor: cor('rede-youtube') },
  tiktok: { nome: 'TikTok', icone: Music2, cor: cor('rede-tiktok') },
  instagram: { nome: 'Instagram', icone: Instagram, cor: cor('rede-instagram') },
  twitch: { nome: 'Twitch', icone: Twitch, cor: cor('rede-twitch') },
  kick: { nome: 'Kick', icone: Radio, cor: cor('rede-kick') },
  facebook: { nome: 'Facebook', icone: Facebook, cor: cor('rede-drive') },
  drive: { nome: 'Google Drive', icone: Cloud, cor: cor('rede-drive') },
  outro: { nome: 'Link', icone: Link2, cor: cor('rede-outro') },
}

export const ehLink = (s: string) => /^https?:\/\//i.test(s.trim())
