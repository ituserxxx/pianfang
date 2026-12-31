/* 全站公共交互 */
(function(){
  var q = document.querySelector('.top-search input');
  if(q){
    var params = new URLSearchParams(location.search);
    if(params.get('q')) q.value = params.get('q');
  }
  document.querySelectorAll('.top-search').forEach(function(form){
    form.addEventListener('submit', function(){
      if(q && !q.value.trim()){ q.value = ''; }
    });
  });
})();
