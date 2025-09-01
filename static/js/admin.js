document.addEventListener("DOMContentLoaded", function(){
  const addBtn = document.getElementById("add-doc");
  const list = document.getElementById("doc-list");
  if (addBtn && list) {
    addBtn.addEventListener("click", function(){
      const wrapper = document.createElement("div");
      wrapper.className = "input-group mb-2";
      wrapper.innerHTML = '<input type="file" name="documents" class="form-control">';
      list.appendChild(wrapper);
    });
  }
});