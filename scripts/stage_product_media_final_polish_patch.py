from __future__ import annotations

from pathlib import Path


SELLER = Path("webapp/js/seller-workspace-products.js")
BUYER = Path("webapp/js/marketplace-app.js")


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count}")
    return text.replace(old, new, 1)


def function_span(text: str, name: str) -> tuple[int, int]:
    marker = f"function {name}("
    start = text.find(marker)
    if start < 0:
        raise SystemExit(f"function {name}: not found")
    brace = text.find("{", start)
    if brace < 0:
        raise SystemExit(f"function {name}: opening brace not found")

    depth = 0
    quote = None
    escaped = False
    line_comment = False
    block_comment = False
    index = brace
    while index < len(text):
        char = text[index]
        nxt = text[index + 1] if index + 1 < len(text) else ""
        if line_comment:
            if char == "\n":
                line_comment = False
        elif block_comment:
            if char == "*" and nxt == "/":
                block_comment = False
                index += 1
        elif quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
        else:
            if char in {"'", '"', '`'}:
                quote = char
            elif char == "/" and nxt == "/":
                line_comment = True
                index += 1
            elif char == "/" and nxt == "*":
                block_comment = True
                index += 1
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    return start, index + 1
        index += 1
    raise SystemExit(f"function {name}: closing brace not found")


def replace_function(text: str, name: str, replacement: str) -> str:
    start, end = function_span(text, name)
    return text[:start] + replacement.strip("\n") + text[end:]


def patch_seller(text: str) -> str:
    text = replace_once(text, "const BUILD = '16.2I.4';", "const BUILD = '16.2I.5';", "seller build")
    text = replace_once(text, "    const VIDEO_MAX_BYTES = 25 * 1024 * 1024;\n", "", "video max constant")

    current_photo_anchor = """function currentPhotoItems(colors) {
    if (!editorState) return [];
    const items = [...editorState.photos];
    (colors || currentEditorColors()).forEach(color => items.push(...ensureColorPhotoScope(color)));
    return Array.from(new Set(items));
}
"""
    cover_helpers = current_photo_anchor + """

function coverPhotoItem(colors) {
    if (!editorState || !editorState.coverKey) return null;
    return currentPhotoItems(colors).find(item => item && item.key === editorState.coverKey) || null;
}

function ensureCoverSelection(colors) {
    if (!editorState) return null;
    const items = currentPhotoItems(colors);
    let cover = items.find(item => item && item.key === editorState.coverKey) || null;
    if (!cover) {
        cover = items[0] || null;
        editorState.coverKey = cover ? cover.key : '';
    }
    return cover;
}
"""
    text = replace_once(text, current_photo_anchor, cover_helpers, "cover helper anchor")

    text = replace_function(text, "renderCoverPreview", """
function renderCoverPreview() {
        const host = editorFields && editorFields.coverPreview;
        if (!host || !editorState) return;
        host.replaceChildren();
        const item = ensureCoverSelection(currentEditorColors());
        const source = photoViewUrl(item);
        if (!item || !source) {
            host.hidden = true;
            return;
        }
        host.hidden = false;
        const media = node('div', 'swp-cover-preview-media');
        const image = node('img');
        image.src = source;
        image.alt = '';
        media.appendChild(image);
        const copy = node('div', 'swp-cover-preview-copy');
        copy.appendChild(node('span', 'swp-cover-preview-kicker', 'Так увидит покупатель'));
        copy.appendChild(node('strong', 'swp-cover-preview-title', clean(editorFields.name.value, 200) || 'Название товара'));
        copy.appendChild(node('span', 'swp-cover-preview-price', money(editorFields.price.value)));
        host.append(media, copy);
    }
""")

    text = replace_function(text, "makeCover", """
function makeCover(key) {
    if (!editorState) return;
    const item = currentPhotoItems(currentEditorColors()).find(photo => photo && photo.key === key);
    if (!item || editorState.coverKey === item.key) return;
    editorState.coverKey = item.key;
    renderMedia();
    haptic();
}
""")

    text = replace_function(text, "mediaItemPreview", """
function mediaItemPreview(item, index) {
        const card = node('div', 'swp-media-item');
        card.dataset.cropMode = item && item.cropState && item.cropState.mode || '';
        card.dataset.preparing = item && item.preparing ? 'true' : 'false';
        const image = node('img');
        image.src = photoViewUrl(item);
        image.alt = '';
        card.appendChild(image);

        const isCover = Boolean(editorState && item && editorState.coverKey === item.key);
        if (isCover) card.appendChild(node('span', 'swp-cover-badge', 'Обложка'));
        const warnings = photoWarnings(item);
        if (warnings.length) card.appendChild(node('span', 'swp-media-warning', warnings.join(' · ')));

        if (index > 0) {
            const left = node('button', 'swp-media-shift is-left', '‹');
            left.type = 'button';
            left.setAttribute('aria-label', 'Сдвинуть фото влево');
            left.addEventListener('click', () => movePhoto(item.key, -1));
            card.appendChild(left);
        }
        if (index < activeMediaPhotos().length - 1) {
            const right = node('button', 'swp-media-shift is-right', '›');
            right.type = 'button';
            right.setAttribute('aria-label', 'Сдвинуть фото вправо');
            right.addEventListener('click', () => movePhoto(item.key, 1));
            card.appendChild(right);
        }

        const actions = node('div', 'swp-media-item-actions');
        if (item.file || item.url) {
            const edit = node('button', 'swp-media-edit-action', '⌗');
            edit.type = 'button';
            edit.disabled = Boolean(item.preparing || (item.file && !item.analysis && !item.url));
            edit.setAttribute('aria-label', 'Скорректировать фото');
            edit.addEventListener('click', () => openCropEditor(item));
            actions.appendChild(edit);
        }
        if (!isCover) {
            const cover = node('button', 'swp-media-cover-action', '★');
            cover.type = 'button';
            cover.setAttribute('aria-label', 'Сделать обложкой');
            cover.addEventListener('click', () => makeCover(item.key));
            actions.appendChild(cover);
        }
        const remove = node('button', '', '×');
        remove.type = 'button';
        remove.setAttribute('aria-label', 'Удалить фото');
        remove.addEventListener('click', () => removePhoto(item.key));
        actions.appendChild(remove);
        card.appendChild(actions);
        return card;
    }
""")

    text = replace_function(text, "renderMedia", """
function renderMedia() {
    if (!editorFields || !editorState) return;
    renderMediaScopes();
    ensureCoverSelection(currentEditorColors());
    const photos = activeMediaPhotos();
    editorFields.mediaHost.replaceChildren();
    photos.forEach((item, index) => editorFields.mediaHost.appendChild(mediaItemPreview(item, index)));
    editorFields.photoButton.disabled = photos.length >= MAX_PHOTOS;
    renderCoverPreview();
}
""")

    text = replace_function(text, "removePhoto", """
function removePhoto(key) {
    const photos = activeMediaPhotos();
    const index = photos.findIndex(item => item.key === key);
    if (index < 0) return;
    const [item] = photos.splice(index, 1);
    if (editorState && editorState.coverKey === key) editorState.coverKey = '';
    releaseLocalPhotoUrls(item);
    ensureCoverSelection(currentEditorColors());
    renderMedia();
}
""")

    text = replace_function(text, "addPhotoFiles", """
function addPhotoFiles(files) {
    const photos = activeMediaPhotos();
    const remaining = MAX_PHOTOS - photos.length;
    const added = [];
    Array.from(files || []).slice(0, remaining).forEach(file => {
        if (!String(file.type || '').startsWith('image/')) return;
        const item = {
            key: 'file-' + Date.now() + '-' + Math.random().toString(36).slice(2),
            file,
            preview: URL.createObjectURL(file),
            preparedPreview: '',
            preparedBlob: null,
            analysis: null,
            cropState: null,
            autoCropState: null,
            cropAdjusted: false,
            preparing: false,
            preparePromise: null,
            prepareError: '',
            existingEditSource: '',
            replaceOriginalUrl: '',
            url: '',
            uploadedThisSession: false
        };
        photos.push(item);
        added.push(item);
    });
    ensureCoverSelection(currentEditorColors());
    renderMedia();
    added.forEach(item => queuePhotoPreparation(item, null, false));
}
""")

    text = replace_function(text, "aiDescription", """
async function aiDescription() {
        clearSectionNotice(editorFields.mediaSection);
        const coverItem = ensureCoverSelection(currentEditorColors());
        if (!coverItem) {
            sectionTone(editorFields.mediaSection, 'Добавьте фото и выберите обложку.', 'error');
            return;
        }
        const button = editorFields.aiButton;
        button.disabled = true;
        const oldText = button.textContent;
        button.textContent = 'Генерируем…';
        try {
            const cover = await ensureAiCover(coverItem);
            sectionTone(editorFields.mediaSection, 'AI анализирует обложку…', 'info');
            const data = await post('/generate-description', {
                photo_url: cover,
                category: editorFields.category.value,
                name: editorFields.name.value,
                brand: editorFields.brand.value
            }, 50000);
            editorFields.description.value = clean(data.description, 2000);
            sectionTone(editorFields.mediaSection, 'Описание подготовлено. Проверьте текст перед сохранением.', 'success');
            haptic('success');
        } catch (error) {
            sectionTone(
                editorFields.mediaSection,
                error.message || 'Не удалось сгенерировать описание',
                error.code === 'AI_RATE_LIMITED' ? 'warning' : 'error'
            );
            haptic('error');
        } finally {
            button.disabled = false;
            button.textContent = oldText;
        }
    }
""")

    text = replace_function(text, "editorFingerprint", """
function editorFingerprint() {
    if (!editorState || !editor) return '';
    const sheet = editor.querySelector('.swp-editor-sheet');
    if (!sheet) return '';
    const fields = Array.from(sheet.querySelectorAll(
        '.swp-input, .swp-select, .swp-textarea, .swp-switch-row input[type="checkbox"]'
    )).map(field => ({
        tag: field.tagName,
        type: field.type || '',
        value: field.type === 'checkbox' ? Boolean(field.checked) : String(field.value || '')
    }));
    const fingerprintPhotos = items => (items || []).map(item => ({
        ref: String(item.url || item.preview || item.key || ''),
        crop: item.cropAdjusted && item.cropState ? {
            mode: item.cropState.mode,
            centerX: Number(item.cropState.centerX || 0),
            centerY: Number(item.cropState.centerY || 0),
            zoom: Number(item.cropState.zoom || 1)
        } : null
    }));
    const photos = fingerprintPhotos(editorState.photos);
    const colorPhotos = Object.fromEntries(
        Object.keys(editorState.colorPhotos || {}).sort((a, b) => a.localeCompare(b, 'ru'))
            .map(color => [color, fingerprintPhotos(editorState.colorPhotos[color])])
    );
    return JSON.stringify({
        fields,
        photos,
        colorPhotos,
        coverKey: String(editorState.coverKey || ''),
        video: String(editorState.videoUrl || '')
    });
}
""")

    text = replace_function(text, "validateForm", """
function validateForm() {
        const name = clean(editorFields.name.value, 200);
        const price = Number(editorFields.price.value);
        if (!name) throw validationError('Укажите название товара', editorFields.name.closest('.swp-field'), editorFields.name);
        if (!Number.isFinite(price) || price < 1 || price > 10000000) {
            throw validationError('Укажите корректную цену', editorFields.price.closest('.swp-field'), editorFields.price);
        }
        const category = editorFields.category.value;
        if (!SUBCATEGORIES[category]) {
            throw validationError('Выберите категорию', editorFields.category.closest('.swp-field'), editorFields.category);
        }
        if (['clothes','shoes'].includes(category) && !editorFields.audience.value) {
            throw validationError('Укажите, для кого товар', editorFields.audience.closest('.swp-field'), editorFields.audience);
        }
        const colors = currentEditorColors();
        const cover = ensureCoverSelection(colors);
        if (!cover) {
            throw validationError('Добавьте хотя бы одно фото товара', editorFields.mediaSection, editorFields.photoButton);
        }
        const rows = currentVariantRows();
        if (!rows.length || rows.length > 200) {
            throw validationError(
                'Проверьте варианты и остатки',
                editorFields.inventorySection,
                editorFields.variantHost.querySelector('input') || editorFields.rebuild
            );
        }
        const previouslySellable = new Set(
            (editorState.originalVariants || [])
                .filter(row => Math.max(0, Number(row.stock) || 0) > 0 && row.color)
                .map(row => String(row.color).trim().toLowerCase())
                .filter(Boolean)
        );
        const currentlySellable = new Set(
            rows
                .filter(row => Math.max(0, Number(row.stock) || 0) > 0 && row.color)
                .map(row => String(row.color).trim().toLowerCase())
                .filter(Boolean)
        );
        for (const color of colors) {
            const folded = color.toLowerCase();
            if (!currentlySellable.has(folded) || previouslySellable.has(folded)) continue;
            if (!ensureColorPhotoScope(color).length) {
                editorState.activeMediaScope = color;
                renderMedia();
                throw validationError(
                    `Добавьте фото для цвета «${color}»: он есть в наличии`,
                    editorFields.mediaSection,
                    editorFields.photoButton
                );
            }
        }
    }
""")

    text = replace_function(text, "uploadPendingMedia", """
async function uploadPendingMedia(colors) {
    const newlyUploaded = [];
    for (const item of currentPhotoItems(colors)) {
        const needsReplacement = Boolean(item.replaceOriginalUrl && item.url === item.replaceOriginalUrl);
        if (!item.url || needsReplacement) {
            await ensurePhotoUploaded(item);
            newlyUploaded.push(item.url);
        }
    }
    return { newlyUploaded, videoUrl: editorState.videoUrl || null };
}
""")

    text = replace_once(
        text,
        "        const colorMedia = serializedColorMedia(colors);\n        const previous = Number(editorFields.previousPrice.value);",
        "        const colorMedia = serializedColorMedia(colors);\n        const coverItem = ensureCoverSelection(colors);\n        const coverUrl = safeImage(coverItem && coverItem.url);\n        const previous = Number(editorFields.previousPrice.value);",
        "save cover resolution",
    )
    text = replace_once(text, "            photo: photos[0] || null,", "            photo: coverUrl || null,", "save cover payload")

    media_start = text.find("        const media = section('Фото и видео');")
    if media_start < 0:
        raise SystemExit("seller media section start not found")
    media_end_marker = "        scroll.appendChild(media);"
    media_end = text.find(media_end_marker, media_start)
    if media_end < 0:
        raise SystemExit("seller media section end not found")
    media_end += len(media_end_marker)
    media_replacement = """        const media = section('Фото');
        media.appendChild(node('p', 'swp-image-quality-intro', 'Лучше всего смотрятся вертикальные фото, где товар виден целиком. Оставляйте немного свободного места вокруг товара.'));
        const guideButton = node('button', 'swp-photo-guide-link', 'Как сфотографировать товар');
        guideButton.type = 'button';
        guideButton.addEventListener('click', openPhotoGuide);
        media.appendChild(guideButton);
        const mediaScopeHost = node('div', 'swp-media-scopes');
        mediaScopeHost.setAttribute('role', 'group');
        mediaScopeHost.setAttribute('aria-label', 'Фото по цветам');
        media.appendChild(mediaScopeHost);
        const coverPreview = node('div', 'swp-cover-preview');
        coverPreview.hidden = true;
        media.appendChild(coverPreview);
        const mediaHost = node('div', 'swp-media-list');
        const photoInput = node('input');
        photoInput.type = 'file';
        photoInput.accept = 'image/*';
        photoInput.multiple = true;
        photoInput.hidden = true;
        photoInput.addEventListener('change', () => {
            addPhotoFiles(photoInput.files);
            photoInput.value = '';
        });
        const photoButton = node('button', 'swp-upload-button', 'Добавить фото');
        photoButton.type = 'button';
        photoButton.addEventListener('click', () => photoInput.click());
        const aiButton = node('button', 'swp-ai-button', 'Сгенерировать описание по фото · Pro');
        aiButton.type = 'button';
        aiButton.addEventListener('click', aiDescription);
        media.append(
            mediaHost,
            photoInput,
            photoButton,
            aiButton,
            node('small', 'swp-media-hint', 'DZ готовит новые фото в JPEG 900×1200. До 5 фото в каждой вкладке. «Общие» необязательны; обложку можно выбрать из любой вкладки.')
        );
        scroll.appendChild(media);"""
    text = text[:media_start] + media_replacement + text[media_end:]

    text = replace_once(
        text,
        "            extraHost, mediaHost, mediaScopeHost, coverPreview, photoInput, photoButton, aiButton, videoInput, videoLabel,",
        "            extraHost, mediaHost, mediaScopeHost, coverPreview, photoInput, photoButton, aiButton,",
        "editor field video refs",
    )

    text = replace_function(text, "normalizeProductMedia", """
function normalizeProductMedia(product) {
        const urls = [];
        const seen = new Set();
        const source = Array.isArray(product && product.photos) ? product.photos : [];
        source.forEach(value => {
            const url = safeImage(value);
            if (url && !seen.has(url) && urls.length < MAX_PHOTOS) {
                seen.add(url);
                urls.push(url);
            }
        });
        return urls;
    }
""")

    text = replace_function(text, "openEditor", """
function openEditor(product) {
    buildEditor();
    const productId = product && product.id != null ? String(product.id) : '';
    const originalVariants = productId
        ? (variantsByProduct.get(productId) || []).map(row => ({ ...row }))
        : [];
    const originalSizes = optionList(product && product.sizes);
    const originalColors = optionList(product && product.colors);
    const mediaUrls = normalizeProductMedia(product || {});
    const originalColorMedia = normalizeProductColorMedia(product || {}, originalColors);
    const generalPhotos = mediaUrls.map((url, index) => existingPhotoItem(url, 'url-' + index));
    const colorPhotos = {};
    originalColors.forEach((color, colorIndex) => {
        colorPhotos[color] = (originalColorMedia[color] || []).map((url, index) => existingPhotoItem(url, `color-${colorIndex}-${index}`));
    });
    const colorItems = Object.values(colorPhotos).flat();
    const requestedCoverUrl = safeImage(product && product.photo);
    let coverItem = [...generalPhotos, ...colorItems].find(item => safeImage(item.url) === requestedCoverUrl) || null;
    if (!coverItem && requestedCoverUrl && generalPhotos.length < MAX_PHOTOS) {
        coverItem = existingPhotoItem(requestedCoverUrl, 'legacy-cover');
        generalPhotos.unshift(coverItem);
    }
    if (!coverItem) coverItem = generalPhotos[0] || colorItems[0] || null;
    const colorMediaUrls = Object.values(originalColorMedia).flat();
    const generalMediaUrls = generalPhotos.map(item => item.url).filter(Boolean);
    const videoUrl = product && product.video_url ? String(product.video_url) : null;
    const extra = product && product.extra_fields && typeof product.extra_fields === 'object'
        ? { ...product.extra_fields }
        : {};
    editorState = {
        product: product || null,
        originalVariants,
        originalSizes,
        originalColors,
        originalColorMedia,
        extra,
        photos: generalPhotos,
        colorPhotos,
        coverKey: coverItem ? coverItem.key : '',
        activeMediaScope: '',
        originalMedia: Array.from(new Set([...generalMediaUrls, ...colorMediaUrls, ...(videoUrl ? [videoUrl] : [])])),
        videoUrl
    };
    editorFields.title.textContent = product ? 'Редактировать товар' : 'Добавить товар';
    editorFields.name.value = product ? clean(product.name, 200) : '';
    editorFields.brand.value = product ? clean(product.brand, 120) : '';
    editorFields.price.value = product && product.price != null ? product.price : '';
    editorFields.previousPrice.value = product && product.previous_price != null ? product.previous_price : '';
    editorFields.category.value = product && SUBCATEGORIES[product.category] ? product.category : 'clothes';
    renderSubcategories();
    editorFields.subcategory.value = product && product.subcategory ? String(product.subcategory) : '';
    editorFields.audience.value = clean(extra.audience, 30);
    renderExtraFields();
    editorFields.description.value = product ? clean(product.description, 2000) : '';
    editorFields.sizes.value = originalSizes.join(',');
    editorFields.colors.value = originalColors.join(',');
    editorFields.specs.value = specsText(product && product.specs);
    editorFields.published.checked = !(extra.is_published === false);
    editorFields.halal.checked = Boolean(product && product.is_halal);
    renderMedia();
    renderVariants(false);
    deleteButton.hidden = !product;
    editorFields.dangerZone.hidden = !product;
    editorTone('', '');
    editorState.baseline = editorFingerprint();
    editor.hidden = false;
    editor.setAttribute('aria-hidden', 'false');
    requestAnimationFrame(() => editor.classList.add('is-open'));
    document.dispatchEvent(new CustomEvent('nevo:seller-product-editor-open'));
    haptic();
}
""")

    text = replace_function(text, "cleanupUnsavedUploads", """
async function cleanupUnsavedUploads() {
    if (!editorState) return;
    const urls = new Set();
    allPhotoItems().forEach(item => {
        if (item.uploadedThisSession && item.url && item.url !== item.replaceOriginalUrl) urls.add(item.url);
        releaseLocalPhotoUrls(item);
    });
    for (const url of urls) await deleteMedia(url);
}
""")

    if "VIDEO_MAX_BYTES" in text or "videoFile" in text or "Выбрать MP4-видео" in text or "accept = 'video/mp4'" in text:
        raise SystemExit("seller patch: new video upload surface still present")
    return text


def patch_buyer(text: str) -> str:
    start, end = function_span(text, "getGeneralProductPhotos")
    body = text[start:end]
    old = "if (photos.length) return [...new Set(photos)];"
    if body.count(old) != 1:
        raise SystemExit(f"buyer general photos: expected one photos-first return, found {body.count(old)}")
    body = body.replace(
        old,
        "const cover = String(product?.photo || '').trim();\n    if (photos.length || cover) return [...new Set([cover, ...photos].filter(Boolean))];",
        1,
    )
    return text[:start] + body + text[end:]


def main() -> None:
    seller = SELLER.read_text(encoding="utf-8")
    buyer = BUYER.read_text(encoding="utf-8")
    patched_seller = patch_seller(seller)
    patched_buyer = patch_buyer(buyer)
    if patched_seller == seller:
        raise SystemExit("seller patch produced no changes")
    if patched_buyer == buyer:
        raise SystemExit("buyer patch produced no changes")
    SELLER.write_text(patched_seller, encoding="utf-8")
    BUYER.write_text(patched_buyer, encoding="utf-8")
    print("PRODUCT_MEDIA_FINAL_POLISH_PATCH_OK")


if __name__ == "__main__":
    main()
