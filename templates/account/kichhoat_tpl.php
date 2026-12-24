<div class="wrap-user tw:mx-auto tw:my-12 tw:max-w-xl tw:rounded-3xl tw:border tw:border-slate-200 tw:bg-white tw:p-6 tw:shadow-xl tw:shadow-blue-950/5 tw:sm:p-10">
    <div class="title-user tw:mb-6">
        <span><?=kichhoat?></span>
    </div>
    <form class="form-user validation-user" novalidate method="post" action="account/kich-hoat?id=<?=$_GET['id']?>" enctype="multipart/form-data">
        <div class="input-group input-user">
            <div class="input-group-prepend">
                <div class="input-group-text"><i class="fa fa-qrcode"></i></div>
            </div>
            <input type="text" class="form-control" id="maxacnhan" name="maxacnhan" placeholder="<?=nhapmakichhoat?>" required>
            <div class="invalid-feedback"><?=vuilongnhapmakichhoat?></div>
        </div>
        <div class="button-user">
            <input type="submit" class="btn btn-primary" name="kichhoat" value="<?=kichhoat?>" disabled>
        </div>
    </form>
</div>
