import { Component, OnInit, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { AIStatus } from '../../core/models';

@Component({
  selector: 'app-settings-view',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="p-5 max-w-4xl space-y-6">
      <div>
        <h2 class="text-lg font-semibold">Configuración, IA y Copias de Seguridad</h2>
        <p class="text-xs text-[var(--sm-text-muted)]">
          Local-first: tus stickers e información permanecen en tu ordenador sin telemetría ni nube obligatoria.
        </p>
      </div>

      @if (aiStatus()) {
        <div class="rounded-xl border border-[var(--sm-border)] bg-[var(--sm-surface)] p-4 space-y-2">
          <h3 class="text-sm font-semibold">Estado del motor de IA local</h3>
          <div class="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
            <div class="p-2.5 rounded-lg bg-[var(--sm-surface-alt)]">
              <div class="text-[var(--sm-text-muted)]">Dispositivo</div>
              <div class="font-semibold uppercase">{{ aiStatus()!.device }} {{ aiStatus()!.torch_cuda_available ? '(GPU CUDA)' : '' }}</div>
            </div>
            <div class="p-2.5 rounded-lg bg-[var(--sm-surface-alt)]">
              <div class="text-[var(--sm-text-muted)]">OpenCLIP</div>
              <div class="font-semibold">{{ aiStatus()!.openclip_available ? 'Instalado' : 'Modo ligero activo' }}</div>
            </div>
            <div class="p-2.5 rounded-lg bg-[var(--sm-surface-alt)]">
              <div class="text-[var(--sm-text-muted)]">RapidOCR</div>
              <div class="font-semibold">{{ aiStatus()!.rapidocr_available ? 'Instalado' : 'No instalado' }}</div>
            </div>
            <div class="p-2.5 rounded-lg bg-[var(--sm-surface-alt)]">
              <div class="text-[var(--sm-text-muted)]">Descarga estimada</div>
              <div class="font-semibold">~{{ aiStatus()!.estimated_download_mb }} MB</div>
            </div>
          </div>
          <div class="pt-2">
            <button (click)="reprocessAll()" class="px-3 py-1.5 rounded-lg bg-[#168C69] text-white text-xs font-medium hover:bg-[#075E54]">
              Reprocesar toda la colección con IA
            </button>
            @if (reprocessMsg()) {
              <span class="ml-3 text-xs text-[#168C69]">{{ reprocessMsg() }}</span>
            }
          </div>
        </div>
      }

      @if (settings()) {
        <div class="rounded-xl border border-[var(--sm-border)] bg-[var(--sm-surface)] p-4 space-y-4 text-sm">
          <h3 class="font-semibold">Preferencias</h3>
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label class="block text-xs text-[var(--sm-text-muted)] mb-1">Proveedor de IA</label>
              <select [(ngModel)]="settings()!.ai_provider" class="w-full px-3 py-2 rounded-lg border border-[var(--sm-border)] bg-[var(--sm-bg)]">
                <option value="local">IA Local (predeterminado, privado)</option>
                <option value="ollama">Ollama (multimodal local)</option>
                <option value="openai">OpenAI API (externo, requiere consentimiento)</option>
              </select>
            </div>
            <div>
              <label class="block text-xs text-[var(--sm-text-muted)] mb-1">Modo de rendimiento</label>
              <select [(ngModel)]="settings()!.performance_mode" class="w-full px-3 py-2 rounded-lg border border-[var(--sm-border)] bg-[var(--sm-bg)]">
                <option value="low_power">Bajo consumo</option>
                <option value="balanced">Equilibrado</option>
                <option value="max_performance">Máximo rendimiento</option>
              </select>
            </div>
            <div>
              <label class="block text-xs text-[var(--sm-text-muted)] mb-1">Umbral de clasificación ({{ settings()!.classification_threshold }})</label>
              <input type="range" min="0.1" max="0.9" step="0.02" [(ngModel)]="settings()!.classification_threshold" class="w-full accent-[#168C69]" />
            </div>
            <div>
              <label class="block text-xs text-[var(--sm-text-muted)] mb-1">Umbral de duplicados pHash ({{ settings()!.duplicate_phash_threshold }})</label>
              <input type="range" min="2" max="16" step="1" [(ngModel)]="settings()!.duplicate_phash_threshold" class="w-full accent-[#168C69]" />
            </div>
          </div>

          <label class="flex items-center gap-2 text-xs">
            <input type="checkbox" [(ngModel)]="settings()!.allow_lan_access" class="accent-[#168C69]" />
            Permitir transferencias por red local (LAN) hacia la app Android mediante código QR
          </label>

          <button (click)="saveSettings()" class="px-4 py-2 rounded-lg bg-[#168C69] hover:bg-[#075E54] text-white text-xs font-medium">
            Guardar configuración
          </button>
          @if (savedMsg()) {
            <span class="ml-3 text-xs text-[#168C69]">{{ savedMsg() }}</span>
          }
        </div>
      }

      <div class="rounded-xl border border-[var(--sm-border)] bg-[var(--sm-surface)] p-4 space-y-3 text-sm">
        <h3 class="font-semibold">Copias de seguridad y exportación de datos</h3>
        <p class="text-xs text-[var(--sm-text-muted)]">
          Las copias incluyen base de datos SQLite, originales, miniaturas, categorías y paquetes. Nunca incluyen claves API.
        </p>
        <div class="flex flex-wrap gap-2">
          <button (click)="downloadBackup()" class="px-3 py-2 rounded-lg bg-[#168C69] text-white text-xs font-medium hover:bg-[#075E54]">
            Crear y descargar copia completa (.zip)
          </button>
          <label class="px-3 py-2 rounded-lg border border-[var(--sm-border)] text-xs cursor-pointer hover:bg-[var(--sm-surface-alt)]">
            Restaurar copia (.zip)
            <input type="file" accept=".zip" (change)="onRestoreFile($event)" class="hidden" />
          </label>
          <a href="/api/exports/json" class="px-3 py-2 rounded-lg border border-[var(--sm-border)] text-xs hover:bg-[var(--sm-surface-alt)]">Exportar JSON</a>
          <a href="/api/exports/csv" class="px-3 py-2 rounded-lg border border-[var(--sm-border)] text-xs hover:bg-[var(--sm-surface-alt)]">Exportar CSV</a>
        </div>
        @if (restoreMsg()) {
          <p class="text-xs text-[#168C69]">{{ restoreMsg() }}</p>
        }
      </div>

      <div class="rounded-xl border border-[var(--sm-border)] bg-[var(--sm-surface)] p-4 space-y-2 text-xs text-[var(--sm-text-muted)]">
        <h3 class="text-sm font-semibold text-[var(--sm-text)]">Importar stickers copiados desde Android (sin root)</h3>
        <p>Copia la carpeta de tu dispositivo Android al PC e impórtala usando «Importar carpeta local»:</p>
        <code class="block p-2 rounded bg-[var(--sm-surface-alt)] text-[var(--sm-text)]">Android/media/com.whatsapp/WhatsApp/Media/WhatsApp Stickers/</code>
        <p>Para WhatsApp Business:</p>
        <code class="block p-2 rounded bg-[var(--sm-surface-alt)] text-[var(--sm-text)]">Android/media/com.whatsapp.w4b/WhatsApp Business/Media/WhatsApp Business Stickers/</code>
      </div>
    </div>
  `,
})
export class SettingsViewComponent implements OnInit {
  private api = inject(ApiService);
  aiStatus = signal<AIStatus | null>(null);
  settings = signal<Record<string, any> | null>(null);
  savedMsg = signal('');
  reprocessMsg = signal('');
  restoreMsg = signal('');

  ngOnInit() {
    this.api.getAiStatus().subscribe((s) => this.aiStatus.set(s));
    this.api.getSettings().subscribe((s) => this.settings.set(s));
  }

  saveSettings() {
    const cur = this.settings();
    if (!cur) return;
    this.api.updateSettings(cur).subscribe((updated) => {
      this.settings.set(updated);
      this.savedMsg.set('Configuración guardada.');
      setTimeout(() => this.savedMsg.set(''), 3000);
    });
  }

  reprocessAll() {
    this.api.reprocessAll().subscribe((job) => {
      this.reprocessMsg.set(`Trabajo en cola (${job.total_items} stickers).`);
    });
  }

  downloadBackup() {
    const form = document.createElement('form');
    form.method = 'POST';
    form.action = '/api/backups/create';
    document.body.appendChild(form);
    form.submit();
    form.remove();
  }

  onRestoreFile(ev: Event) {
    const input = ev.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    this.api.restoreBackup(file).subscribe((res) => {
      this.restoreMsg.set(`Restaurados ${res.restored_files} archivos correctamente.`);
    });
  }
}
