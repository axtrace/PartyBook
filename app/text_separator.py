import re
import errno


class TextSeparator(object):
    """
    Split text to sentences, the way depends on mode value
    If the mode is by_sense, bot try to make sentences even if they finished without a dot
    Else the bot make sentences just only by newline symbols
    """

    SENTENCE_END = r'(?<=[.!?])\s+(?=[А-ЯA-Z])'

    @staticmethod
    def format_prose(text):
        text = ' '.join(text.split())
        if text and not text.endswith(('.', '!', '?')):
            text += '.'
        return text

    @classmethod
    def split_chunks(cls, text, mode, size=5):
        """Keep the source between boundaries so /poem_mode can change after upload."""
        text = text.strip().replace('\r\n', '\n').replace('\r', '\n')
        boundary = r'\n+'
        if mode == 'by_sense':
            boundary += '|' + cls.SENTENCE_END

        chunks = []
        start = 0
        for count, match in enumerate(re.finditer(boundary, text), 1):
            if count % size == 0:
                chunks.append(text[start:match.start()])
                start = match.end()
        if start < len(text):
            chunks.append(text[start:])
        return chunks

    def __init__(self, in_text='', mode=''):
        """Constructor"""
        try:
            self._input_text = in_text
            self._spit_text_to_sensenses(mode=mode)
        except OSError as e:
            if e.errno != errno.EEXIST:
                raise
        pass

    def get_sentences(self):
        return self._output_sentences

    def _spit_text_to_sensenses(self, mode):
        text = self._input_text
        spec_regex = r'\w[\n\r\f\v]+[0-9A-ZА-Я]'
        dot_without_space_regex = r'\w\\.\w\w'  # ex: отстраняются от работы.Важнейший принцип работы мозга
        if mode == 'by_sense':
            # replace [letter or digit] + newline + big letter after --> '. '
            text = re.sub(spec_regex, self._new_strings_to_space, text,
                          flags=re.M)
            # replace [letter or digit] + dot + two letters after --> '. '
            text = re.sub(dot_without_space_regex, self._add_space_to_dot,
                          text,
                          flags=re.M)
            # make one big string from all textlines and then separate them by dot
            text = re.sub(r'\s+', ' ', text, flags=re.M)
            self._output_sentences = self._simple_sent_tokenize(text)
            # todo: auto detect lang
            # todo: limit max sentence size
        else:
            self._output_sentences = text.split(sep='\n')
        pass

    def _new_strings_to_space(self, matchobj):
        # replace newstring to '. '
        text_piace = matchobj.group(0)
        return re.sub(r'[\n\r\f\v]+', '. ', text_piace, flags=re.M)

    def _add_space_to_dot(self, matchobj):
        # replace '.' to '. '
        text_piace = matchobj.group(0)
        return re.sub(r'\\.', '. ', text_piace, flags=re.M)

    def _simple_sent_tokenize(self, text):
        """
        Простая токенизация предложений без NLTK
        Разбивает текст по точкам, восклицательным и вопросительным знакам
        """
        sentences = re.split(self.SENTENCE_END, text)

        # Очищаем и фильтруем предложения
        cleaned_sentences = []
        for sentence in sentences:
            sentence = self.format_prose(sentence)
            if sentence and len(sentence) > 5:  # Игнорируем очень короткие фрагменты
                cleaned_sentences.append(sentence)
        
        return cleaned_sentences

    def _print(self):
        for sent in self._output_sentences:
            print(sent)
        pass
