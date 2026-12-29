import os
import warnings
from bs4 import BeautifulSoup as bs, CData, NavigableString, XMLParsedAsHTMLWarning
import ebooklib
from ebooklib import epub

# Фильтруем предупреждения о парсинге XML как HTML
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)


class EpubReader():
    # reade text from epub file

    def __init__(self, epub_path=''):
        self.epub_path = epub_path
        if epub_path != '':
            self.book = epub.read_epub(epub_path)
            self.spine_ids = self._get_spine_ids()
            self.item_ids = self._get_item_ids()
            self.item_ids.sort(key=self._sort_by_spine) # sort list of docs ids in order they follow in spine_ids
            print(f"📚 EPUB загружен: {len(self.item_ids)} элементов для обработки")
            print(f"📋 Элементы: {self.item_ids[:10]}{'...' if len(self.item_ids) > 10 else ''}")
        else:
            self.book = None
        pass

    def _get_item_ids(self):
        item_ids = []
        doc_item_list = self.book.get_items_of_type(ebooklib.ITEM_DOCUMENT)
        for elem in doc_item_list:
            item_ids.append(elem.id)
        return item_ids

    def _get_spine_ids(self):
        spine_ids = []
        for sp in self.book.spine:
            spine_ids.append(sp[0])
        return spine_ids

    def get_booktitle(self):
        if self.book is None:
            return ''
        return self.book.title

    def get_toc(self):
        # return table of content
        if self.book is None:
            return ''
        return self.book.toc

    def _sort_by_spine(self, item):
        # for sorting list of items by list of ids from spine.
        # epub readers read book in spine order
        if item not in self.spine_ids:
            return 0
        return self.spine_ids.index(item)

    @staticmethod
    def _extract_text(root):
        """Keep verse lines without breaking words at inline markup."""
        blocks = {'p', 'div', 'section', 'blockquote', 'li', 'h1', 'h2', 'h3',
                  'h4', 'h5', 'h6', 'tr'}
        lines = []
        parts = []

        def finish_line(force=False):
            line = ' '.join(''.join(parts).split())
            if line or force:
                lines.append(line)
            parts.clear()

        def visit(node):
            if type(node) in (NavigableString, CData):
                parts.append(node)
            elif node.name == 'br':
                finish_line(force=True)
            elif node.name == 'pre':
                finish_line()
                for br in node.find_all('br'):
                    br.replace_with('\n')
                lines.extend(line.rstrip() for line in node.get_text().splitlines())
            elif node.name:
                if node.name in blocks:
                    finish_line()
                for child in node.children:
                    visit(child)
                if node.name in blocks:
                    finish_line()

        visit(root)
        finish_line()
        return '\n'.join(lines).strip()

    def get_next_item_text(self):
        # return text of next item with type ITEM_DOCUMENT
        max_attempts = 100  # Ограничиваем количество попыток для предотвращения бесконечного цикла
        attempts = 0
        
        while len(self.item_ids) > 0 and attempts < max_attempts:
            attempts += 1
            item_id = self.item_ids.pop(0)
            remaining = len(self.item_ids)
            print(f"📖 Обрабатываем элемент: {item_id} (осталось: {remaining})")
            
            try:
                item_doc = self.book.get_item_with_id(item_id)
                
                if item_doc is None:
                    print(f"⚠️ Элемент {item_id} не найден, пропускаем")
                    continue  # Переходим к следующему элементу
                
                # Декодируем содержимое
                try:
                    content = item_doc.content.decode('utf-8')
                except UnicodeDecodeError:
                    print(f"⚠️ Ошибка декодирования UTF-8 для {item_id}, пробуем latin-1")
                    content = item_doc.content.decode('latin-1')
                
                soup = bs(content, "xml")
                
                text = self._extract_text(soup.body or soup)

                if text.strip():
                    print(f"📄 Извлечен текст длиной {len(text)} символов из {item_id}")
                    print(f"📄 Превью текста: {text[:100]}...")
                    return text
                else:
                    print(f"⚠️ Пустой текст в элементе {item_id}, пропускаем")
                    continue  # Переходим к следующему элементу
                    
            except Exception as e:
                print(f"❌ Ошибка при обработке элемента {item_id}: {e}")
                import traceback
                print(f"❌ Traceback: {traceback.format_exc()}")
                continue  # Переходим к следующему элементу
        
        if attempts >= max_attempts:
            print(f"⚠️ Достигнуто максимальное количество попыток ({max_attempts}), прекращаем обработку")
        
        print("📚 Все элементы книги обработаны")
        return None
