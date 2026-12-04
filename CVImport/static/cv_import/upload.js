const uploadField = document.querySelector("input[type=file][data-max-bytes]");
uploadField.addEventListener("change", () => {
  const file = uploadField.files[0];
  const tooLarge = file && file.size > Number(uploadField.dataset.maxBytes);
  uploadField.setCustomValidity(tooLarge ? uploadField.dataset.sizeError : "");
  if (tooLarge) {
    uploadField.reportValidity();
  }
});
