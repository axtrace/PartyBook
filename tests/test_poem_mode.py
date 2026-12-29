import unittest
from unittest.mock import Mock, call, patch

from book_reader import BookReader
from epub_reader import EpubReader
from message_queue_processor import MessageQueueProcessor


class TestPoemMode(unittest.TestCase):
    def setUp(self):
        with patch('book_reader.BooksLibrary'), patch('txt_file.DbManager'):
            self.reader = BookReader()
        self.chunks = []
        db = self.reader.chunk_manager.db
        db.save_chunks_batch.side_effect = self.save_chunks
        db.get_chunk.side_effect = lambda book_id, pos: self.chunks[pos]

    def save_chunks(self, book_id, chunks):
        self.chunks.extend(chunks)
        return len(chunks)

    def chapter_text(self, body):
        reader = EpubReader()
        reader.item_ids = ['verse']
        reader.book = Mock()
        item = reader.book.get_item_with_id.return_value
        item.content = f'<html><body>{body}</body></html>'.encode()
        return reader.get_next_item_text()

    def test_verse_breaks_and_inline_markup(self):
        text = self.chapter_text(
            '<div><p>Rain on <em>glass</em>,<br/>\n  One lamp below.<br/><br/>I wait.</p>'
            '<p>Wind crosses the lane.</p></div>'
        )
        self.assertEqual(text, 'Rain on glass,\nOne lamp below.\n\nI wait.\nWind crosses the lane.')

    def test_preformatted_verse(self):
        self.assertEqual(self.chapter_text('<pre>Я\n\nТут<br/>Дома</pre>'), 'Я\n\nТут\nДома')

    def test_switch_after_default_upload(self):
        text = self.chapter_text('<p>Я<br/>и<br/><br/>ты<br/>у<br/>воды</p><p>One<br/>Two</p>')
        reader = self.reader
        self.assertEqual(reader.chunk_manager.create_chunks(3, text, 'by_sense'), 2)
        self.assertEqual(self.chunks, ['Я\nи\n\nты\nу\nводы', 'One\nTwo'])

        reader.books_lib.get_current_book.side_effect = [
            (3, 'Water', 0, 'poem'), (3, 'Water', 1, 'normal')
        ]
        self.assertEqual(reader.get_next_portion(7), 'Я\nи\n\nты\nу\nводы')
        self.assertEqual(reader.get_next_portion(7), 'One Two.')
        self.assertEqual(reader.books_lib.update_book_pos.call_args_list,
                         [call(7, 3, 1), call(7, 3, 2)])

    @patch('books_library.BooksLibrary')
    @patch('message_queue_processor.EpubReader')
    @patch('message_queue_processor.DbManager')
    @patch('txt_file.DbManager')
    def test_explicit_line_mode(self, chunk_db, book_db, epub, library):
        text = 'A. B. C. D. E. F.\n2\n3\n4\n5\n6'
        epub.return_value.get_booktitle.return_value = 'Water'
        epub.return_value.item_ids = ['verse']
        epub.return_value.get_next_item_text.side_effect = [text, None]
        chunk_db.return_value.save_chunks_batch.side_effect = self.save_chunks
        book_db.return_value.get_or_create_book.return_value = 3
        processor = MessageQueueProcessor()
        processor._send_telegram_notification = Mock()
        processor._make_filename = Mock(return_value='water')
        result = processor._process_epub_completely(7, 9, 'poem.epub', 'by_newline', '')
        self.assertTrue(result['success'], result)
        library.return_value.update_book_mode.assert_called_once_with(7, 3, 'poem')
        self.assertEqual(self.chunks, ['A. B. C. D. E. F.\n2\n3\n4\n5', '6'])

    def test_prose_keeps_five_sentence_chunks(self):
        first = 'We walk. We stop! A bell rings. We listen. What now?'
        text = first + ' We walk on.'
        self.reader.chunk_manager.create_chunks(3, text, 'by_sense')
        self.assertEqual(self.chunks, [first, 'We walk on.'])
