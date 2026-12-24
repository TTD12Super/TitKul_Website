<button class="dangkyngay" type="button" aria-label="Mở biểu mẫu đăng ký tư vấn" aria-haspopup="dialog" title="Đăng ký tư vấn">
    <span><i class="fas fa-file-alt" aria-hidden="true"></i></span>
    <span class="dangkyngay-label">Đăng ký tư vấn</span>
</button>

<style>
.dangkyngay {
    position: fixed;
    left: 15px;
    bottom: 80px;
    z-index: 999;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 6px 12px 6px 6px;
    border: 1px solid #d9e5f4;
    border-radius: 999px;
    background: #fff;
    box-shadow: 0 8px 22px rgba(27, 63, 111, .16);
    cursor: pointer;
}

.dangkyngay>span:first-child {
    position: relative;
    z-index: 2;
    display: block;
    width: 44px;
    background: var(--color-main);
    border: 1px solid var(--color-main);
    color: #fff;
    height: 44px;
    text-align: center;
    line-height: 40px;
    font-size: 22px;
    text-transform: capitalize;
    font-weight: 500;
    border-radius: 25px;
    cursor: pointer;
    border: 1px solid #ffffff4a;
}

.dangkyngay:hover > span:first-child {
    background: #fff;
    color: var(--color-main);
}

.dangkyngay:focus-visible {
    outline: 3px solid #fff;
    outline-offset: 4px;
}

.dangkyngay-label {
    position: static;
    padding: 0 3px 0 0;
    border-radius: 0;
    background: transparent;
    color: #102a56;
    font-size: 12px;
    font-weight: 700;
    white-space: nowrap;
    opacity: 1;
    pointer-events: none;
    transition: opacity .2s ease;
}

.dangkyngay:hover .dangkyngay-label,
.dangkyngay:focus-visible .dangkyngay-label {
    opacity: 1;
}

.dangkyngay:focus-visible {
    outline: 3px solid rgba(53, 128, 218, .45);
    outline-offset: 3px;
}

@media (max-width: 767px) {
    .dangkyngay {
        position: static;
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 8px;
        margin: 22px auto 30px;
    }

    .dangkyngay-label {
        position: static;
        display: inline-block;
        margin-left: 8px;
        transform: none;
        opacity: 1;
        pointer-events: auto;
        width: auto;
        height: auto;
        border: 0;
        background: #102a56;
        color: #fff;
        line-height: 1.2;
        font-size: 12px;
        padding: 7px 10px;
    }
}

</style>
