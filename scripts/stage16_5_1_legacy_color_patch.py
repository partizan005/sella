from pathlib import Path

path = Path('webapp/js/stage16-5-seller-size-fit.js')
source = path.read_text(encoding='utf-8')
old = '''        const sync = () => {
            input.value = selected.join(',');
            input.dispatchEvent(new Event('input', { bubbles: true }));
            input.dispatchEvent(new Event('change', { bubbles: true }));
            const legacy = overlay.querySelector('[data-dz-legacy-inventory]');
            if (legacy) {
                legacy.dataset.dzLegacyPrepared = '0';
                if (activeMigration) activeMigration.prepared = false;
                updateMigrationStatus();
            } else {
                const inventory = Array.from(overlay.querySelectorAll('.swp-section')).find(section =>
                    clean(section.querySelector('.swp-section-title')?.textContent, 100) === 'Размеры, цвета и остатки');
                const rebuild = Array.from(inventory?.querySelectorAll('button') || []).find(button =>
                    clean(button.textContent, 120).startsWith('Перестроить варианты'));
                rebuild?.click();
            }
            render();
        };
'''
new = '''        const sync = () => {
            input.value = selected.join(',');
            const legacy = overlay.querySelector('[data-dz-legacy-inventory]');
            input.dispatchEvent(new Event('input', { bubbles: true }));
            if (legacy) {
                legacy.dataset.dzLegacyPrepared = '0';
                if (activeMigration) activeMigration.prepared = false;
                updateMigrationStatus();
            } else {
                input.dispatchEvent(new Event('change', { bubbles: true }));
            }
            render();
        };
'''
if source.count(old) != 1:
    raise SystemExit(f'legacy color sync block count={source.count(old)}')
path.write_text(source.replace(old, new, 1), encoding='utf-8')
print('STAGE16_5_1_LEGACY_COLOR_PATCH_OK')
