export interface CategoryBrief {
  id: string;
  name: string;
  slug: string;
  group_name: string;
  icon?: string;
  color?: string;
  source: string;
  confidence?: number;
  reason?: string;
}

export interface TagBrief {
  id: string;
  name: string;
  color?: string;
}

export interface PackBrief {
  id: string;
  name: string;
  is_animated: boolean;
}

export interface Sticker {
  id: string;
  original_name: string;
  custom_name?: string;
  format: string;
  file_size: number;
  width: number;
  height: number;
  is_animated: boolean;
  duration_ms?: number;
  frame_count: number;
  imported_at: string;
  ocr_text?: string;
  ocr_text_normalized?: string;
  ai_description?: string;
  emotions: string[];
  ai_confidence?: number;
  processing_status: string;
  review_status: string;
  is_favorite: boolean;
  is_deleted: boolean;
  sha256: string;
  phash?: string;
  thumbnail_url: string;
  preview_url: string;
  original_url: string;
  categories: CategoryBrief[];
  tags: TagBrief[];
  packs: PackBrief[];
}

export interface StickerListResponse {
  items: Sticker[];
  total: number;
  page: number;
  page_size: number;
}

export interface Category {
  id: string;
  name: string;
  slug: string;
  group_name: string;
  parent_id?: string;
  icon?: string;
  color?: string;
  sort_order: number;
  is_system: boolean;
  sticker_count: number;
}

export interface PackItem {
  sticker_id: string;
  position: number;
  emojis: string;
  thumbnail_url: string;
  is_animated: boolean;
  format: string;
  file_size: number;
  width: number;
  height: number;
}

export interface StickerPack {
  id: string;
  name: string;
  author: string;
  description?: string;
  tray_icon_url?: string;
  is_animated: boolean;
  validation_status: string;
  validation_errors: string[];
  version: number;
  item_count: number;
  created_at: string;
  updated_at: string;
  items: PackItem[];
}

export interface DuplicateGroup {
  id: string;
  match_type: string;
  similarity_score: number;
  status: string;
  items: {
    sticker: Sticker;
    similarity_score: number;
    is_primary: boolean;
  }[];
}

export interface ProcessingJob {
  id: string;
  job_type: string;
  status: string;
  total_items: number;
  processed_items: number;
  error_count: number;
  errors: string[];
}

export interface TransferCreateResponse {
  token: string;
  download_url: string;
  qr_image_base64: string;
  expires_at: string;
  sha256: string;
  lan_enabled: boolean;
  warning?: string;
}

export interface AIStatus {
  provider: string;
  device: string;
  openclip_available: boolean;
  rapidocr_available: boolean;
  torch_cuda_available: boolean;
  models_downloaded: string[];
  estimated_download_mb: number;
}
