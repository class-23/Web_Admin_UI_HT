/**
 * 工具函数模块
 * 提供通用工具函数
 */
window.Utils = (function () {
    'use strict';

    /**
     * 读取 Cookie 值
     * @param {string} name - Cookie 名称
     * @returns {string|null}
     */
    function getCookie(name) {
        if (!document.cookie || document.cookie.length === 0) {
            return null;
        }
        var cookies = document.cookie.split(';');
        for (var i = 0; i < cookies.length; i++) {
            var cookie = cookies[i].trim();
            if (cookie.indexOf(name + '=') === 0) {
                return decodeURIComponent(cookie.substring(name.length + 1));
            }
        }
        return null;
    }

    /**
     * 手机号脱敏，中间4位替换为 ****
     * @param {string} phone - 完整手机号
     * @returns {string}
     */
    function maskPhone(phone) {
        if (!phone || phone.length !== 11) {
            return phone || '';
        }
        return phone.substring(0, 3) + '****' + phone.substring(7);
    }

    /**
     * 防抖函数
     * @param {Function} fn - 需要防抖的函数
     * @param {number} delay - 延迟时间（毫秒）
     * @returns {Function}
     */
    function debounce(fn, delay) {
        var timer = null;
        return function () {
            var context = this;
            var args = arguments;
            if (timer) {
                clearTimeout(timer);
            }
            timer = setTimeout(function () {
                fn.apply(context, args);
                timer = null;
            }, delay || 300);
        };
    }

    /**
     * 日期格式化 YYYY-MM-DD[ HH:MM:SS]
     * @param {string|Date} dateStr - 日期字符串或 Date 对象
     * @param {boolean} [withTime=false] - true 时输出 YYYY-MM-DD HH:MM:SS
     * @returns {string}
     */
    function formatDate(dateStr, withTime) {
        if (!dateStr) return '';
        var date = new Date(dateStr);
        if (isNaN(date.getTime())) return dateStr;
        var year = date.getFullYear();
        var month = String(date.getMonth() + 1).padStart(2, '0');
        var day = String(date.getDate()).padStart(2, '0');
        var result = year + '-' + month + '-' + day;
        if (withTime) {
            var hours = String(date.getHours()).padStart(2, '0');
            var minutes = String(date.getMinutes()).padStart(2, '0');
            var seconds = String(date.getSeconds()).padStart(2, '0');
            result += ' ' + hours + ':' + minutes + ':' + seconds;
        }
        return result;
    }

    /**
     * 获取首字母（用于头像）
     * @param {string} name - 用户名
     * @returns {string}
     */
    function getInitials(name) {
        if (!name) return '?';
        return name.charAt(0).toUpperCase();
    }

    /**
     * 根据用户名 hash 生成头像背景色
     * @param {string} name - 用户名
     * @returns {string}
     */
    function generateAvatarColor(name) {
        if (!name) return '#CBD5E1';
        var colors = [
            '#0891B2', '#0E7490', '#155E75',
            '#16A34A', '#15803D',
            '#2563EB', '#1D4ED8',
            '#7C3AED', '#6D28D9',
            '#DC2626', '#B91C1C',
            '#EA580C', '#C2410C',
            '#D97706', '#B45309'
        ];
        var hash = 0;
        for (var i = 0; i < name.length; i++) {
            hash = name.charCodeAt(i) + ((hash << 5) - hash);
        }
        var index = Math.abs(hash) % colors.length;
        return colors[index];
    }

    return {
        getCookie: getCookie,
        maskPhone: maskPhone,
        debounce: debounce,
        formatDate: formatDate,
        getInitials: getInitials,
        generateAvatarColor: generateAvatarColor
    };
})();
