
document.addEventListener('DOMContentLoaded', function(){
    var isbnInput = document.querySelector('#id_isbn');
    if(!isbnInput) return;
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.textContent = 'Buscar dados (OpenLibrary)';
    btn.className = 'btn btn-outline-primary btn-sm ms-2';
    isbnInput.parentNode.appendChild(btn);

    btn.addEventListener('click', function(){
        var val = isbnInput.value.trim();
        if(!val) { alert('Informe o ISBN'); return; }
        var url = '/api/openlibrary/';
        url += '?isbn=' + encodeURIComponent(val);
        fetch(url, {credentials:'same-origin'})
            .then(function(resp){ return resp.json(); })
            .then(function(data){
                if(data && data.found && data.metadata){
                    var m = data.metadata;
                    if(m.title && document.querySelector('#id_titulo')) document.querySelector('#id_titulo').value = m.title;
                    if(m.author && document.querySelector('#id_autor')) document.querySelector('#id_autor').value = m.author;
                    if(m.year && document.querySelector('#id_ano_publicacao')) document.querySelector('#id_ano_publicacao').value = m.year;
                    if(m.pages && document.querySelector('#id_num_paginas')) document.querySelector('#id_num_paginas').value = m.pages;
                    if(m.publisher && document.querySelector('#id_editora')) document.querySelector('#id_editora').value = m.publisher;
                    if(m.description && document.querySelector('#id_descricao')) document.querySelector('#id_descricao').value = m.description;
                    alert('Dados preenchidos (quando encontrados). Revise antes de salvar.');
                } else {
                    alert('Nenhum dado encontrado para esse ISBN.');
                }
            })
            .catch(function(err){
                console.error(err);
                alert('Erro ao consultar Open Library.');
            });
    });
});
