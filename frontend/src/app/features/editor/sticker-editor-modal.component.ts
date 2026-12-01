import { Component, input, output, signal, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { Sticker } from '../../core/models';

@Component({
  selector: 'app-sticker-editor-modal',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-xs p-4">
      <div class="w-full max-w-3xl rounded-2xl border border-[var(--sm-border)] bg-[var(--sm-surface)] shadow-2xl overflow-hidden">
        <div class="flex items-center justify-between px-5 py-3.5 border-b border-[var(--sm-border)]">
          <div>
            <h2 class="text-base font-semibold">Editor de sticker (no destructivo)</h2>
            <p class="text-xs text-[var(--sm-text-muted)]">
              {{ sticker().is_animated ? 'Sticker animado: las ediciones conservan la animación.' : 'Sticker estático: se guardará como una nueva copia.' }}
            </p>
          </div>
          <button (click)="closed.emit()" class="px-2.5 py-1 rounded-lg hover:bg-[var(--sm-surface-alt)] text-sm">✕</button>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-5 p-5">
          <div class="flex flex-col items-center justify-center rounded-xl border border-[var(--sm-border)] sticker-checkerboard p-4 min-h-[280px]">
            <img
              [src]="sticker().preview_url"
              [alt]="sticker().original_name"
              [style.transform]="'rotate(' + rotateDeg() + 'deg) scaleX(' + (flipH() ? -1 : 1) + ') scaleY(' + (flipV() ? -1 : 1) + ')'"
              [style.filter]="'brightness(' + brightness() + ') contrast(' + contrast() + ')'"
              class="max-h-60 max-w-60 object-contain transition-transform duration-150"
            />
            @if (textOverlay()) {
              <div
                class="mt-2 px-2 py-0.5 rounded font-bold text-center"
                [style.color]="textColor()"
                [style.font-size.px]="18"
                [style.text-shadow]="'-1px -1px 0 ' + textOutline() + ', 1px -1px 0 ' + textOutline() + ', -1px 1px 0 ' + textOutline() + ', 1px 1px 0 ' + textOutline()"
              >
                {{ textOverlay() }}
              </div>
            }
          </div>

          <div class="space-y-3 text-sm">
            <div class="flex gap-2">
              <button (click)="rotateDeg.set((rotateDeg() + 90) % 360)" class="flex-1 py-2 rounded-lg border border-[var(--sm-border)] hover:bg-[var(--sm-surface-alt)]">↻ Girar 90°</button>
              <button (click)="flipH.set(!flipH())" class="flex-1 py-2 rounded-lg border border-[var(--sm-border)] hover:bg-[var(--sm-surface-alt)]">⇄ Voltear H</button>
              <button (click)="flipV.set(!flipV())" class="flex-1 py-2 rounded-lg border border-[var(--sm-border)] hover:bg-[var(--sm-surface-alt)]">⇅ Voltear V</button>
            </div>

            <div>
              <label class="block text-xs text-[var(--sm-text-muted)] mb-1">Brillo ({{ brightness() }})</label>
              <input type="range" min="0.5" max="1.6" step="0.05" [ngModel]="brightness()" (ngModelChange)="brightness.set($event)" class="w-full accent-[#168C69]" />
            </div>
            <div>
              <label class="block text-xs text-[var(--sm-text-muted)] mb-1">Contraste ({{ contrast() }})</label>
              <input type="range" min="0.5" max="1.6" step="0.05" [ngModel]="contrast()" (ngModelChange)="contrast.set($event)" class="w-full accent-[#168C69]" />
            </div>

            <div class="grid grid-cols-2 gap-2">
              <div>
                <label class="block text-xs text-[var(--sm-text-muted)] mb-1">Borde (px)</label>
                <input type="number" min="0" max="24" [ngModel]="borderWidth()" (ngModelChange)="borderWidth.set($event)" class="w-full px-2.5 py-1.5 rounded-lg border border-[var(--sm-border)] bg-[var(--sm-bg)]" />
              </div>
              <div>
                <label class="block text-xs text-[var(--sm-text-muted)] mb-1">Color borde</label>
                <input type="color" [ngModel]="borderColor()" (ngModelChange)="borderColor.set($event)" class="w-full h-9 rounded-lg border border-[var(--sm-border)] bg-transparent cursor-pointer" />
              </div>
            </div>

            <div>
              <label class="block text-xs text-[var(--sm-text-muted)] mb-1">Texto superpuesto</label>
              <input type="text" placeholder="Ej. JAJAJA" [ngModel]="textOverlay()" (ngModelChange)="textOverlay.set($event)" class="w-full px-3 py-1.5 rounded-lg border border-[var(--sm-border)] bg-[var(--sm-bg)]" />
            </div>

            <div class="grid grid-cols-3 gap-2">
              <div>
                <label class="block text-xs text-[var(--sm-text-muted)] mb-1">Color texto</label>
                <input type="color" [ngModel]="textColor()" (ngModelChange)="textColor.set($event)" class="w-full h-8 rounded border border-[var(--sm-border)]" />
              </div>
              <div>
                <label class="block text-xs text-[var(--sm-text-muted)] mb-1">Contorno</label>
                <input type="color" [ngModel]="textOutline()" (ngModelChange)="textOutline.set($event)" class="w-full h-8 rounded border border-[var(--sm-border)]" />
              </div>
              <div>
                <label class="block text-xs text-[var(--sm-text-muted)] mb-1">Posición</label>
                <select [ngModel]="textPosition()" (ngModelChange)="textPosition.set($event)" class="w-full h-8 px-2 rounded border border-[var(--sm-border)] bg-[var(--sm-bg)]">
                  <option value="bottom">Abajo</option>
                  <option value="center">Centro</option>
                  <option value="top">Arriba</option>
                </select>
              </div>
            </div>
          </div>
        </div>

        <div class="flex items-center justify-end gap-2 px-5 py-3.5 border-t border-[var(--sm-border)] bg-[var(--sm-surface-alt)]">
          <button (click)="closed.emit()" class="px-4 py-2 rounded-lg border border-[var(--sm-border)] text-sm hover:bg-[var(--sm-surface)]">Cancelar</button>
          <button [disabled]="saving()" (click)="save()" class="px-4 py-2 rounded-lg bg-[#168C69] hover:bg-[#075E54] text-white text-sm font-medium disabled:opacity-50">
            {{ saving() ? 'Guardando...' : 'Guardar como nuevo sticker' }}
          </button>
        </div>
      </div>
    </div>
  `,
})
export class StickerEditorModalComponent {
  private api = inject(ApiService);
  sticker = input.required<Sticker>();
  closed = output<void>();
  saved = output<Sticker>();

  rotateDeg = signal(0);
  flipH = signal(false);
  flipV = signal(false);
  brightness = signal(1.0);
  contrast = signal(1.0);
  borderWidth = signal(0);
  borderColor = signal('#FFFFFF');
  textOverlay = signal('');
  textColor = signal('#FFFFFF');
  textOutline = signal('#000000');
  textPosition = signal('bottom');
  saving = signal(false);

  save() {
    this.saving.set(true);
    this.api
      .editSticker(this.sticker().id, {
        rotate_deg: this.rotateDeg(),
        flip_horizontal: this.flipH(),
        flip_vertical: this.flipV(),
        brightness: this.brightness(),
        contrast: this.contrast(),
        border_width: this.borderWidth(),
        border_color: this.borderColor(),
        text_overlay: this.textOverlay() || null,
        text_color: this.textColor(),
        text_outline_color: this.textOutline(),
        text_position: this.textPosition(),
        save_as_new: true,
      })
      .subscribe({
        next: (res) => {
          this.saving.set(false);
          this.saved.emit(res);
        },
        error: () => this.saving.set(false),
      });
  }
}
