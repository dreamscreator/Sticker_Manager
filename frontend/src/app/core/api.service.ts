import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  AIStatus,
  Category,
  DuplicateGroup,
  ProcessingJob,
  Sticker,
  StickerListResponse,
  StickerPack,
  TransferCreateResponse,
} from './models';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private http = inject(HttpClient);

  listStickers(filters: Record<string, string | number | boolean | undefined>): Observable<StickerListResponse> {
    let params = new HttpParams();
    for (const [k, v] of Object.entries(filters)) {
      if (v !== undefined && v !== null && v !== '') {
        params = params.set(k, String(v));
      }
    }
    return this.http.get<StickerListResponse>('/api/stickers', { params });
  }

  searchStickers(body: Record<string, unknown>): Observable<StickerListResponse> {
    return this.http.post<StickerListResponse>('/api/stickers/search', body);
  }

  importFiles(files: File[]): Observable<any> {
    const fd = new FormData();
    for (const f of files) {
      fd.append('files', f, f.name);
    }
    return this.http.post('/api/stickers/import', fd);
  }

  importFolder(folder_path: string, recursive = true): Observable<any> {
    return this.http.post('/api/stickers/import-folder', { folder_path, recursive });
  }

  updateSticker(id: string, patch: Record<string, unknown>): Observable<Sticker> {
    return this.http.patch<Sticker>(`/api/stickers/${id}`, patch);
  }

  restoreSticker(id: string): Observable<Sticker> {
    return this.http.post<Sticker>(`/api/stickers/${id}/restore`, {});
  }

  deleteSticker(id: string, permanent = false): Observable<any> {
    return this.http.delete(`/api/stickers/${id}?permanent=${permanent}`);
  }

  bulkUpdate(payload: Record<string, unknown>): Observable<any> {
    return this.http.post('/api/stickers/bulk-update', payload);
  }

  bulkDelete(sticker_ids: string[], permanent = false): Observable<any> {
    return this.http.post('/api/stickers/bulk-delete', { sticker_ids, permanent });
  }

  editSticker(id: string, payload: Record<string, unknown>): Observable<Sticker> {
    return this.http.post<Sticker>(`/api/stickers/${id}/edit`, payload);
  }

  listCategories(): Observable<Category[]> {
    return this.http.get<Category[]>('/api/categories');
  }

  createCategory(payload: { name: string; group_name?: string; icon?: string; color?: string }): Observable<Category> {
    return this.http.post<Category>('/api/categories', payload);
  }

  deleteCategory(id: string): Observable<any> {
    return this.http.delete(`/api/categories/${id}`);
  }

  reorderCategoryStickers(categoryId: string, stickerIds: string[]): Observable<any> {
    return this.http.post(`/api/categories/${categoryId}/reorder`, { sticker_ids: stickerIds });
  }

  listSmartCollections(): Observable<any[]> {
    return this.http.get<any[]>('/api/smart-collections');
  }

  listPacks(): Observable<StickerPack[]> {
    return this.http.get<StickerPack[]>('/api/packs');
  }

  createPack(payload: { name: string; author?: string; is_animated?: boolean; sticker_ids?: string[] }): Observable<StickerPack> {
    return this.http.post<StickerPack>('/api/packs', payload);
  }

  updatePack(id: string, payload: Record<string, unknown>): Observable<StickerPack> {
    return this.http.patch<StickerPack>(`/api/packs/${id}`, payload);
  }

  deletePack(id: string): Observable<any> {
    return this.http.delete(`/api/packs/${id}`);
  }

  removeStickerFromPack(packId: string, stickerId: string): Observable<StickerPack> {
    return this.http.delete<StickerPack>(`/api/packs/${packId}/stickers/${stickerId}`);
  }

  removeStickersFromPack(packId: string, stickerIds: string[]): Observable<StickerPack> {
    return this.http.post<StickerPack>(`/api/packs/${packId}/remove-stickers`, { sticker_ids: stickerIds });
  }

  autoSplitPack(category_id: string, pack_prefix?: string): Observable<StickerPack[]> {
    return this.http.post<StickerPack[]>('/api/packs/auto-split', { category_id, pack_prefix });
  }

  exportPackZipUrl(id: string): string {
    return `/api/packs/${id}/export`;
  }

  createTransferQr(pack_id: string): Observable<TransferCreateResponse> {
    return this.http.post<TransferCreateResponse>('/api/transfers', { pack_id });
  }

  listDuplicates(): Observable<DuplicateGroup[]> {
    return this.http.get<DuplicateGroup[]>('/api/duplicates');
  }

  scanDuplicates(): Observable<DuplicateGroup[]> {
    return this.http.post<DuplicateGroup[]>('/api/duplicates/scan', {});
  }

  mergeDuplicates(group_id: string, keep_sticker_id: string, delete_sticker_ids: string[]): Observable<any> {
    return this.http.post('/api/duplicates/merge', { group_id, keep_sticker_id, delete_sticker_ids });
  }

  ignoreDuplicate(group_id: string): Observable<any> {
    return this.http.post(`/api/duplicates/${group_id}/ignore`, {});
  }

  listJobs(): Observable<ProcessingJob[]> {
    return this.http.get<ProcessingJob[]>('/api/jobs');
  }

  getAiStatus(): Observable<AIStatus> {
    return this.http.get<AIStatus>('/api/ai/status');
  }

  reprocessAll(): Observable<ProcessingJob> {
    return this.http.post<ProcessingJob>('/api/ai/reprocess-all', {});
  }

  getSettings(): Observable<Record<string, any>> {
    return this.http.get<Record<string, any>>('/api/settings');
  }

  updateSettings(values: Record<string, any>): Observable<Record<string, any>> {
    return this.http.patch<Record<string, any>>('/api/settings', { values });
  }

  restoreBackup(file: File): Observable<any> {
    const fd = new FormData();
    fd.append('file', file, file.name);
    return this.http.post('/api/backups/restore', fd);
  }
}
