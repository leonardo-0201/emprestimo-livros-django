from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta, date
from django.db import models

from django.db import models
from django.core.exceptions import ValidationError

import re
import logging
try:
    import requests
except Exception:
    requests = None

logger = logging.getLogger(__name__)


class Livro(models.Model):
    GENEROS_CHOICES = [
        # Ficção
        ('Romance', 'Romance'),
        ('Aventura', 'Aventura'),
        ('Fantasia', 'Fantasia'),
        ('Ficção Científica', 'Ficção Científica'),
        ('Distopia', 'Distopia'),
        ('Suspense', 'Suspense'),
        ('Mistério', 'Mistério'),
        ('Terror', 'Terror'),
        ('Policial', 'Policial'),
        ('Drama', 'Drama'),
        ('Humor', 'Humor'),
        ('Realismo Mágico', 'Realismo Mágico'),

        # Não Ficção
        ('História', 'História'),
        ('Filosofia', 'Filosofia'),
        ('Psicologia', 'Psicologia'),
        ('Sociologia', 'Sociologia'),
        ('Política', 'Política'),
        ('Economia', 'Economia'),
        ('Religião', 'Religião'),
        ('Espiritualidade', 'Espiritualidade'),
        ('Educação', 'Educação'),
        ('Autoajuda', 'Autoajuda'),
        ('Negócios', 'Negócios'),
        ('Marketing', 'Marketing'),
        ('Tecnologia', 'Tecnologia'),
        ('Ciência', 'Ciência'),
        ('Saúde', 'Saúde'),
        ('Meio Ambiente', 'Meio Ambiente'),
        ('Direito', 'Direito'),

        # Infantil / Juvenil
        ('Infantil', 'Infantil'),
        ('Infantojuvenil', 'Infantojuvenil'),
        ('Conto de Fadas', 'Conto de Fadas'),
        ('Fábulas', 'Fábulas'),

        # Outros
        ('Poesia', 'Poesia'),
        ('Teatro', 'Teatro'),
        ('HQ/Mangá', 'HQ / Mangá'),
        ('Clássico', 'Clássico'),
        ('Ensaio', 'Ensaio'),
        ('Antologia', 'Antologia'),
        ('Manual', 'Manual'),
        ('Técnico', 'Técnico'),
        ('Didático', 'Didático'),
    ]

    titulo = models.CharField(max_length=200)
    autor = models.CharField(max_length=200)
    editora = models.CharField(max_length=100, blank=True, null=True)
    ano_publicacao = models.IntegerField()
    isbn = models.CharField(max_length=20, unique=True)

    # Flag to indicate metadata fetch attempt
    meta_fetched = models.BooleanField(default=False, editable=False)

    @staticmethod
    def _clean_isbn(raw_isbn: str):
        if not raw_isbn:
            return None
        s = str(raw_isbn).strip().upper()
        s = re.sub(r'[^0-9X]', '', s)
        if len(s) in (10, 13):
            return s
        return None

    @staticmethod
    def fetch_metadata_from_openlibrary(isbn: str, timeout: int = 8):
        """Robust lookup to Open Library search API."""
        clean = Livro._clean_isbn(isbn)
        if not clean:
            return None

        url = "https://openlibrary.org/search.json"
        params = {"isbn": clean}
        data = None
        # try requests first
        try:
            if requests:
                resp = requests.get(url, params=params, timeout=timeout)
                resp.raise_for_status()
                data = resp.json()
            else:
                import urllib.request, urllib.parse, json
                full = url + "?" + urllib.parse.urlencode(params)
                with urllib.request.urlopen(full, timeout=timeout) as resp:
                    raw = resp.read()
                    data = json.loads(raw.decode('utf-8'))
        except Exception as e:
            logger.warning("OpenLibrary lookup error for ISBN %s: %s", isbn, str(e))
            return None

        if not isinstance(data, dict):
            return None
        docs = data.get('docs')
        if not docs or not isinstance(docs, list):
            return None
        doc = docs[0]

        title = doc.get('title') or doc.get('title_suggest') or None

        authors = doc.get('author_name')
        author = None
        if isinstance(authors, list) and authors:
            try:
                author = ", ".join([str(a) for a in authors])
            except Exception:
                author = None

        year = None
        if isinstance(doc.get('first_publish_year'), int):
            year = doc.get('first_publish_year')
        else:
            py = doc.get('publish_year')
            if isinstance(py, list) and py:
                try:
                    year = int(py[0])
                except Exception:
                    year = None

        pages = None
        nop = doc.get('number_of_pages_median')
        if isinstance(nop, int):
            pages = nop
        else:
            np2 = doc.get('number_of_pages')
            if isinstance(np2, int):
                pages = np2

        publisher = None
        pubs = doc.get('publisher')
        if isinstance(pubs, list) and pubs:
            publisher = str(pubs[0])

        description = None
        fs = doc.get('first_sentence')
        if isinstance(fs, dict):
            description = fs.get('value')
        elif isinstance(fs, str):
            description = fs
        if not description:
            if isinstance(doc.get('subtitle'), str):
                description = doc.get('subtitle')
            elif isinstance(doc.get('note'), str):
                description = doc.get('note')

        return {
            'title': title,
            'author': author,
            'year': year,
            'pages': pages,
            'publisher': publisher,
            'description': description,
        }

    def save(self, *args, **kwargs):
        # normalize isbn
        if getattr(self, 'isbn', None):
            cleaned = Livro._clean_isbn(self.isbn)
            if cleaned:
                self.isbn = cleaned
            else:
                raise ValidationError({'isbn': 'ISBN inválido (deve ser ISBN-10 ou ISBN-13).'})
        should_try = bool(self.isbn and not getattr(self, 'meta_fetched', False) and (not getattr(self,'titulo',None) or not getattr(self,'autor',None) or not getattr(self,'ano_publicacao',None) or not getattr(self,'num_paginas',None)))
        if should_try:
            meta = Livro.fetch_metadata_from_openlibrary(self.isbn)
            if meta:
                if meta.get('title') and not getattr(self,'titulo',None):
                    self.titulo = meta.get('title')
                if meta.get('author') and not getattr(self,'autor',None):
                    self.autor = meta.get('author')
                if meta.get('year') and not getattr(self,'ano_publicacao',None):
                    try:
                        self.ano_publicacao = int(meta.get('year'))
                    except Exception:
                        pass
                if meta.get('pages') and not getattr(self,'num_paginas',None):
                    try:
                        self.num_paginas = int(meta.get('pages'))
                    except Exception:
                        pass
                if meta.get('publisher') and not getattr(self,'editora',None):
                    self.editora = meta.get('publisher')
                if meta.get('description') and not getattr(self,'descricao',None):
                    self.descricao = meta.get('description')
            self.meta_fetched = True
        super(Livro, self).save(*args, **kwargs)
    genero = models.CharField(max_length=100, choices=GENEROS_CHOICES, blank=True, null=True)
    num_paginas = models.IntegerField(blank=True, null=True)
    data_aquisicao = models.DateField(blank=True, null=True)
    descricao = models.TextField(blank=True, null=True)
    quantidade = models.PositiveIntegerField(default=1)
    disponivel = models.BooleanField(default=True)
    tombamento = models.PositiveBigIntegerField(default=1)
    observacao = models.CharField(max_length=500)

    def __str__(self):
        return f"{self.titulo} - {self.autor} ({self.ano_publicacao})"
    
    def validate_unique(self, exclude=None):
        super().validate_unique(exclude)
        if Livro.objects.exclude(pk=self.pk).filter(isbn=self.isbn).exists():
            raise ValidationError({'isbn': 'Já existe um livro cadastrado com este ISBN.'})




# 📌 Cadastro de Empréstimos
class Emprestimo(models.Model):
    usuario = models.ForeignKey(User, on_delete=models.CASCADE)  # Quem pegou o livro
    livro = models.ForeignKey(Livro, on_delete=models.CASCADE)
    leitor = models.ForeignKey('Leitor', on_delete=models.CASCADE)
    data_emprestimo = models.DateField(auto_now_add=True)
    data_prevista_devolucao = models.DateField(default=timezone.now() + timedelta(days=7))
    data_devolucao = models.DateField(null=True, blank=True)
    estado_conservacao = models.CharField(
    max_length=50,
    choices=[
        ('ótimo', 'Ótimo'),
        ('bom', 'Bom'),
        ('regular', 'Regular'),
        ('ruim', 'Ruim'),
        ('danificado', 'Danificado')
    ],
    blank=True,
    null=True
)

    observacoes_conservacao = models.TextField(blank=True, null=True)
   

    def __str__(self):
        return f"{self.leitor} - {self.livro.titulo}"

    @property
    def statusprazo(self):
        if self.data_devolucao:
            return 'devolvido'
        elif self.data_prevista_devolucao < date.today():
            return 'vencido'
        elif (self.data_prevista_devolucao - date.today()).days <= 3:
            return 'avencer'
        else:
            return 'noprazo'
        
class Leitor(models.Model):
    nome = models.CharField(max_length=200)
    cpf = models.CharField(max_length=14, unique=True)
    turma = models.CharField(max_length=100, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    telefone = models.CharField(max_length=20, blank=True, null=True)  

    def __str__(self):
        return f"{self.nome} ({self.turma})"
    