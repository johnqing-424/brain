import { App, Modal } from 'obsidian';

export class QuickAskModal extends Modal {
  private onSubmit: (question: string) => void;

  constructor(app: App, onSubmit: (question: string) => void) {
    super(app);
    this.onSubmit = onSubmit;
  }

  onOpen() {
    const { contentEl } = this;
    contentEl.createEl("h2", { text: "快速问答" });

    const input = contentEl.createEl("input", { type: "text" });
    input.style.width = "100%";
    input.placeholder = "请输入您的问题...";
    input.focus();

    const submitButton = contentEl.createEl("button", { text: "提问" });
    submitButton.style.marginTop = "10px";
    submitButton.style.float = "right";

    const handleSubmit = () => {
      const question = input.value;
      if (question) {
        this.onSubmit(question);
        this.close();
      }
    };

    input.addEventListener("keydown", (evt) => {
      if (evt.key === "Enter") {
        evt.preventDefault();
        handleSubmit();
      }
    });

    submitButton.addEventListener("click", handleSubmit);
  }

  onClose() {
    const { contentEl } = this;
    contentEl.empty();
  }
}
